# Superset Bridge Proxy - Clean Project Structure

## Core Components

### Production Files
- **`proxy_server.py`** - Main PostgreSQL wire protocol proxy server
- **`mcp_bridge_real.py`** - MCP integration layer with real Aurora connectivity
- **`config.py`** - Configuration management and environment setup
- **`superset_bridge_daemon.py`** - 24/7 daemon wrapper for production deployment

### Management & Deployment
- **`start_proxy.sh`** - Complete proxy management script (start/stop/status/logs)
- **`superset-bridge.service`** - Systemd service configuration for production
- **`requirements.txt`** - Python dependencies

### Configuration
- **`.env`** - Environment configuration (production values)
- **`.env.template`** - Environment template for setup

### Documentation
- **`README.md`** - Usage instructions and setup guide
- **`DESIGN_KNOWLEDGE.md`** - Technical architecture and design decisions

### Testing
- **`unit-test/`** - Unit test suite for all components

## Key Features Implemented

✅ **PostgreSQL Wire Protocol Compatibility**
- Full protocol implementation with SSL negotiation
- Proper data type handling (BIGINT, NUMERIC, TEXT)
- Transaction support (BEGIN/COMMIT/ROLLBACK)

✅ **Real Aurora Data Access**
- MCP integration for actual database queries
- Complex regression query support
- Test runner mapping query support
- Intelligent fallback when MCP unavailable

✅ **Zero Code Changes Required**
- Works with existing test_reg_stats.py unchanged
- Automatic proxy environment detection
- Seamless integration with testset_lib_aurora_utils

✅ **Production Ready**
- 24/7 daemon operation
- Comprehensive logging
- Health monitoring
- Graceful error handling

## Usage

```bash
# Start proxy
./start_proxy.sh start-daemon

# Check status
./start_proxy.sh status

# View logs
./start_proxy.sh logs

# Stop proxy
./start_proxy.sh stop
```

## Client Connection

Applications connect using standard Aurora credentials:
- **Host**: localhost
- **Port**: 3306
- **User**: postgres
- **Database**: postgres
- **Password**: DEFAULT_PASSWORD

Environment variables for test_reg_stats.py:
```bash
export AURORA_ENDPOINT=localhost
export AURORA_PASSWORD=DEFAULT_PASSWORD
export ENVIRONMENT=local
```

The proxy transparently routes all queries through MCP tools to real Aurora database.
