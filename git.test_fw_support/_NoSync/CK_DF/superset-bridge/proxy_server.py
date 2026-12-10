"""PostgreSQL Wire Protocol Proxy Server for Aurora via MCP"""
import asyncio
import logging
import socket
import struct
import hashlib
import json
from typing import Dict, List, Any, Optional, Tuple
from mcp_bridge_real import real_mcp_bridge as mcp_bridge
from config import config

logger = logging.getLogger(__name__)


class PostgreSQLMessage:
    """PostgreSQL message types and utilities"""

    # Message types
    STARTUP_MESSAGE = b'\x00'
    PASSWORD_MESSAGE = b'p'
    QUERY = b'Q'
    TERMINATE = b'X'
    SSL_REQUEST = b'\x00'

    # Response types
    AUTHENTICATION_OK = b'R'
    PARAMETER_STATUS = b'S'
    BACKEND_KEY_DATA = b'K'
    READY_FOR_QUERY = b'Z'
    ROW_DESCRIPTION = b'T'
    DATA_ROW = b'D'
    COMMAND_COMPLETE = b'C'
    ERROR_RESPONSE = b'E'
    NOTICE_RESPONSE = b'N'

    # SSL codes
    SSL_REQUEST_CODE = 80877103


class PostgreSQLProxy:
    """PostgreSQL wire protocol proxy server"""

    def __init__(self):
        self.server = None
        self.clients = {}
        self.client_counter = 0

    async def start(self):
        """Start the proxy server"""
        if not config.validate_config():
            logger.error("Configuration validation failed")
            return False

        # Initialize MCP bridge
        if not await mcp_bridge.initialize():
            logger.error("MCP bridge initialization failed")
            return False

        try:
            self.server = await asyncio.start_server(
                self.handle_client,
                config.PROXY_HOST,
                config.PROXY_PORT
            )

            addr = self.server.sockets[0].getsockname()
            logger.info(f"Superset Bridge Proxy started on {addr[0]}:{addr[1]}")
            logger.info(f"Clients should connect with: host={config.AURORA_ENDPOINT}, port={config.PROXY_PORT}, user={config.AURORA_USERNAME}, database={config.AURORA_DBNAME}")

            async with self.server:
                await self.server.serve_forever()

        except Exception as e:
            logger.error(f"Failed to start proxy server: {e}")
            return False

    async def handle_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        """Handle client connection"""
        client_id = self.client_counter
        self.client_counter += 1

        client_addr = writer.get_extra_info('peername')
        logger.info(f"Client {client_id} connected from {client_addr}")

        client_info = {
            'id': client_id,
            'addr': client_addr,
            'authenticated': False,
            'database': None,
            'user': None
        }

        self.clients[client_id] = client_info

        try:
            await self.handle_postgresql_protocol(client_id, reader, writer)
        except Exception as e:
            logger.error(f"Error handling client {client_id}: {e}")
        finally:
            writer.close()
            await writer.wait_closed()
            if client_id in self.clients:
                del self.clients[client_id]
            logger.info(f"Client {client_id} disconnected")

    async def handle_ssl_negotiation(self, client_id: int, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> bool:
        """Handle SSL negotiation - reject SSL requests"""
        try:
            # Read the first message to check if it's an SSL request
            length_data = await reader.read(4)
            if not length_data:
                return False

            length = struct.unpack('!I', length_data)[0]

            # If length is 8, this might be an SSL request
            if length == 8:
                code_data = await reader.read(4)
                if not code_data:
                    return False

                code = struct.unpack('!I', code_data)[0]

                if code == PostgreSQLMessage.SSL_REQUEST_CODE:
                    logger.info(f"Client {client_id} requested SSL - rejecting")
                    # Send SSL rejection (single byte 'N')
                    writer.write(b'N')
                    await writer.drain()
                    # Continue with normal startup after SSL rejection
                    return True

            # Not an SSL request, put the data back for normal processing
            # We need to handle this differently since we can't "unread" data
            # Store the data for the startup handler to use
            self.clients[client_id]['startup_data'] = length_data + (await reader.read(length - 4) if length > 4 else b'')
            return True

        except Exception as e:
            logger.error(f"SSL negotiation error for client {client_id}: {e}")
            return False

    async def handle_postgresql_protocol(self, client_id: int, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        """Handle PostgreSQL wire protocol"""
        client_info = self.clients[client_id]

        # Handle potential SSL request first
        if not await self.handle_ssl_negotiation(client_id, reader, writer):
            return

        # Handle startup message
        if not await self.handle_startup(client_id, reader, writer):
            return

        # Authentication phase
        if not await self.handle_authentication(client_id, reader, writer):
            return

        # Pre-connection health check to trigger Aurora engine initialization
        await self.perform_health_check(client_id, writer)

        # Send ready for query
        await self.send_ready_for_query(writer, 'I')

        client_info['authenticated'] = True
        logger.info(f"Client {client_id} authenticated successfully")

        # Main query loop
        while True:
            try:
                message_type = await reader.read(1)
                if not message_type:
                    break

                length = struct.unpack('!I', await reader.read(4))[0]
                payload = await reader.read(length - 4)

                if message_type == PostgreSQLMessage.QUERY:
                    query = payload.decode('utf-8').rstrip('\x00')
                    await self.handle_query(client_id, query, writer)

                elif message_type == PostgreSQLMessage.TERMINATE:
                    logger.info(f"Client {client_id} sent terminate message")
                    break

                else:
                    logger.warning(f"Client {client_id} sent unhandled message type: {message_type}")

            except asyncio.IncompleteReadError:
                logger.info(f"Client {client_id} disconnected unexpectedly")
                break
            except Exception as e:
                logger.error(f"Error processing message from client {client_id}: {e}")
                await self.send_error(writer, "INTERNAL_ERROR", f"Server error: {e}")
                break

    async def handle_startup(self, client_id: int, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> bool:
        """Handle PostgreSQL startup message"""
        try:
            client_info = self.clients[client_id]

            # Check if we have cached startup data from SSL negotiation
            if 'startup_data' in client_info:
                startup_data = client_info['startup_data']
                length = struct.unpack('!I', startup_data[:4])[0]
                payload = startup_data[4:length]
                del client_info['startup_data']  # Clean up
            else:
                # Read startup message normally
                length = struct.unpack('!I', await reader.read(4))[0]
                payload = await reader.read(length - 4)

            # Parse startup parameters
            protocol_version = struct.unpack('!I', payload[:4])[0]
            params_data = payload[4:].decode('utf-8').rstrip('\x00')

            params = {}
            pairs = params_data.split('\x00')
            for i in range(0, len(pairs) - 1, 2):
                if i + 1 < len(pairs):
                    params[pairs[i]] = pairs[i + 1]

            client_info = self.clients[client_id]
            client_info['user'] = params.get('user', '')
            client_info['database'] = params.get('database', '')

            logger.info(f"Client {client_id} startup: user={client_info['user']}, database={client_info['database']}")

            # Validate expected connection parameters
            if (client_info['user'] != config.AURORA_USERNAME or
                client_info['database'] != config.AURORA_DBNAME):
                await self.send_error(writer, "AUTHENTICATION_FAILED",
                    f"Expected user='{config.AURORA_USERNAME}' and database='{config.AURORA_DBNAME}'")
                return False

            return True

        except Exception as e:
            logger.error(f"Error handling startup for client {client_id}: {e}")
            await self.send_error(writer, "PROTOCOL_ERROR", "Invalid startup message")
            return False

    async def handle_authentication(self, client_id: int, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> bool:
        """Handle authentication (simplified password check)"""
        try:
            # Send authentication request (cleartext password)
            auth_request = struct.pack('!cI I', PostgreSQLMessage.AUTHENTICATION_OK, 8, 3)
            writer.write(auth_request)
            await writer.drain()

            # Read password message
            message_type = await reader.read(1)
            if message_type != PostgreSQLMessage.PASSWORD_MESSAGE:
                await self.send_error(writer, "PROTOCOL_ERROR", "Expected password message")
                return False

            length = struct.unpack('!I', await reader.read(4))[0]
            password_payload = await reader.read(length - 4)
            password = password_payload.decode('utf-8').rstrip('\x00')

            # Validate password
            if password != config.AURORA_PASSWORD:
                await self.send_error(writer, "AUTHENTICATION_FAILED", "Invalid password")
                return False

            # Send authentication OK
            auth_ok = struct.pack('!cI I', PostgreSQLMessage.AUTHENTICATION_OK, 8, 0)
            writer.write(auth_ok)

            # Send parameter status messages
            await self.send_parameter_status(writer, "server_version", "13.0")
            await self.send_parameter_status(writer, "server_encoding", "UTF8")
            await self.send_parameter_status(writer, "client_encoding", "UTF8")
            await self.send_parameter_status(writer, "is_superuser", "off")
            await self.send_parameter_status(writer, "session_authorization", config.AURORA_USERNAME)

            # Send backend key data (dummy values)
            backend_key = struct.pack('!cI II', PostgreSQLMessage.BACKEND_KEY_DATA, 12, client_id, 12345)
            writer.write(backend_key)

            await writer.drain()
            return True

        except Exception as e:
            logger.error(f"Authentication error for client {client_id}: {e}")
            await self.send_error(writer, "AUTHENTICATION_FAILED", "Authentication failed")
            return False

    async def perform_health_check(self, client_id: int, writer: asyncio.StreamWriter):
        """Perform silent health check to trigger Aurora engine initialization"""
        try:
            logger.debug(f"Client {client_id} performing health check to initialize Aurora engine")

            # Execute a minimal query to trigger Aurora Utils lazy initialization
            # This ensures that aurora_engine is available before client applications check it
            health_query = "SELECT 1 as health_check"
            success, result = await mcp_bridge.execute_query(health_query)

            if success:
                logger.debug(f"Client {client_id} health check successful - Aurora engine initialized")
            else:
                logger.warning(f"Client {client_id} health check failed but continuing - fallback mode active")

        except Exception as e:
            logger.warning(f"Client {client_id} health check error: {e} - continuing with fallback mode")
            # Don't fail the connection - the health check is best-effort
            pass

    async def handle_query(self, client_id: int, query: str, writer: asyncio.StreamWriter):
        """Handle SQL query via MCP bridge"""
        logger.info(f"Client {client_id} query: {query[:100]}{'...' if len(query) > 100 else ''}")

        try:
            # Execute query via MCP
            success, result = await mcp_bridge.execute_query(query)

            if success:
                await self.send_query_result(writer, result)
            else:
                error_msg = result.get('error', 'Unknown error')
                error_type = result.get('error_type', 'GENERAL_ERROR')
                await self.send_error(writer, error_type, error_msg)

            await self.send_ready_for_query(writer, 'I')

        except Exception as e:
            logger.error(f"Query execution error for client {client_id}: {e}")
            await self.send_error(writer, "EXECUTION_ERROR", f"Query execution failed: {e}")
            await self.send_ready_for_query(writer, 'I')

    async def send_query_result(self, writer: asyncio.StreamWriter, result: Dict[str, Any]):
        """Send query result to client"""
        if 'data' in result and 'columns' in result:
            # SELECT query result
            columns = result['columns']
            rows = result['data']

            # Send row description with type information
            column_types = result.get('column_types', {})
            await self.send_row_description(writer, columns, column_types)

            # Send data rows
            for row in rows:
                await self.send_data_row(writer, columns, row)

            # Send command complete
            row_count = len(rows)
            await self.send_command_complete(writer, f"SELECT {row_count}")

        elif 'affected_rows' in result:
            # INSERT/UPDATE/DELETE result
            affected_rows = result['affected_rows']
            await self.send_command_complete(writer, f"UPDATE {affected_rows}")

        else:
            # Other query result
            message = result.get('message', 'OK')
            await self.send_command_complete(writer, message)

    async def send_row_description(self, writer: asyncio.StreamWriter, columns: List[str], column_types: Dict[str, str] = None):
        """Send row description message with proper type information"""
        num_fields = len(columns)

        # Build message
        message = struct.pack('!H', num_fields)

        for col in columns:
            col_bytes = col.encode('utf-8') + b'\x00'
            message += col_bytes  # Column name
            message += struct.pack('!I', 0)  # Table OID
            message += struct.pack('!H', 0)  # Column attribute number

            # Determine PostgreSQL OID based on column name and type info
            data_type_oid = self.get_postgresql_oid(col, column_types)
            message += struct.pack('!I', data_type_oid)  # Data type OID
            message += struct.pack('!h', -1)  # Data type size
            message += struct.pack('!i', -1)  # Type modifier (signed)
            message += struct.pack('!H', 0)  # Format code (text)

        # Send with header
        header = struct.pack('!cI', PostgreSQLMessage.ROW_DESCRIPTION, len(message) + 4)
        writer.write(header + message)
        await writer.drain()

    def get_postgresql_oid(self, column_name: str, column_types: Dict[str, str] = None) -> int:
        """Get appropriate PostgreSQL OID for column based on name and type"""
        # Common PostgreSQL OIDs
        POSTGRESQL_OIDS = {
            'INTEGER': 23,    # int4
            'BIGINT': 20,     # int8
            'NUMERIC': 1700,  # numeric
            'DECIMAL': 1700,  # numeric
            'FLOAT': 701,     # float8
            'TEXT': 25,       # text
            'VARCHAR': 1043,  # varchar
        }

        # Use explicit type info if provided
        if column_types and column_name in column_types:
            col_type = column_types[column_name].upper()
            return POSTGRESQL_OIDS.get(col_type, 25)  # Default to text

        # Infer type from column name for common regression query columns
        column_lower = column_name.lower()
        if any(keyword in column_lower for keyword in ['count', 'total_', 'no_']):
            return POSTGRESQL_OIDS['BIGINT']  # count() and sum() results are typically bigint
        elif any(keyword in column_lower for keyword in ['percentage', 'ratio', 'avg']):
            return POSTGRESQL_OIDS['NUMERIC']  # percentage and ratios are typically numeric
        else:
            return POSTGRESQL_OIDS['TEXT']  # Default to text

    async def send_data_row(self, writer: asyncio.StreamWriter, columns: List[str], row: Dict[str, Any]):
        """Send data row message"""
        num_fields = len(columns)

        # Build message
        message = struct.pack('!H', num_fields)

        for col in columns:
            value = row.get(col, '') if isinstance(row, dict) else (row[columns.index(col)] if len(row) > columns.index(col) else '')
            if value is None:
                # NULL value - use signed integer for -1
                message += struct.pack('!i', -1)
            else:
                value_str = str(value)
                value_bytes = value_str.encode('utf-8')
                message += struct.pack('!I', len(value_bytes))
                message += value_bytes

        # Send with header
        header = struct.pack('!cI', PostgreSQLMessage.DATA_ROW, len(message) + 4)
        writer.write(header + message)
        await writer.drain()

    async def send_command_complete(self, writer: asyncio.StreamWriter, command: str):
        """Send command complete message"""
        command_bytes = command.encode('utf-8') + b'\x00'
        header = struct.pack('!cI', PostgreSQLMessage.COMMAND_COMPLETE, len(command_bytes) + 4)
        writer.write(header + command_bytes)
        await writer.drain()

    async def send_parameter_status(self, writer: asyncio.StreamWriter, name: str, value: str):
        """Send parameter status message"""
        name_bytes = name.encode('utf-8') + b'\x00'
        value_bytes = value.encode('utf-8') + b'\x00'
        message = name_bytes + value_bytes
        header = struct.pack('!cI', PostgreSQLMessage.PARAMETER_STATUS, len(message) + 4)
        writer.write(header + message)
        await writer.drain()

    async def send_ready_for_query(self, writer: asyncio.StreamWriter, status: str = 'I'):
        """Send ready for query message"""
        status_bytes = status.encode('utf-8')
        header = struct.pack('!cI', PostgreSQLMessage.READY_FOR_QUERY, 5)
        writer.write(header + status_bytes)
        await writer.drain()

    async def send_error(self, writer: asyncio.StreamWriter, code: str, message: str):
        """Send error response message"""
        # Build error message
        error_msg = b'S' + b'ERROR\x00'  # Severity
        error_msg += b'C' + code.encode('utf-8') + b'\x00'  # Code
        error_msg += b'M' + message.encode('utf-8') + b'\x00'  # Message
        error_msg += b'\x00'  # End marker

        header = struct.pack('!cI', PostgreSQLMessage.ERROR_RESPONSE, len(error_msg) + 4)
        writer.write(header + error_msg)
        await writer.drain()

    async def stop(self):
        """Stop the proxy server"""
        if self.server:
            self.server.close()
            await self.server.wait_closed()
            logger.info("Proxy server stopped")


# Main entry point
if __name__ == "__main__":
    proxy = PostgreSQLProxy()

    try:
        asyncio.run(proxy.start())
    except KeyboardInterrupt:
        logger.info("Shutting down proxy server...")
        asyncio.run(proxy.stop())
    except Exception as e:
        logger.error(f"Proxy server error: {e}")
