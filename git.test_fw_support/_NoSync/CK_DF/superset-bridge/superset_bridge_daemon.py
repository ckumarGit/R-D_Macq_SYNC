"""Daemon script for running Superset Bridge Proxy as a background service"""
import os
import sys
import signal
import logging
import asyncio
import argparse
from pathlib import Path
from proxy_server import PostgreSQLProxy
from config import config

logger = logging.getLogger(__name__)


class SupersetBridgeDaemon:
    """Daemon wrapper for the Superset Bridge Proxy"""

    def __init__(self, pid_file: str = "/tmp/superset-bridge.pid"):
        self.pid_file = pid_file
        self.proxy = None
        self.running = False

    def start(self, daemonize: bool = True):
        """Start the daemon"""
        # Check if already running
        if self.is_running():
            print(f"Superset Bridge is already running (PID: {self.get_pid()})")
            return False

        if daemonize:
            self.daemonize()

        # Write PID file
        with open(self.pid_file, 'w') as f:
            f.write(str(os.getpid()))

        # Setup signal handlers
        signal.signal(signal.SIGTERM, self.signal_handler)
        signal.signal(signal.SIGINT, self.signal_handler)

        logger.info("Starting Superset Bridge Proxy daemon...")

        try:
            self.proxy = PostgreSQLProxy()
            self.running = True
            asyncio.run(self.proxy.start())
        except Exception as e:
            logger.error(f"Failed to start proxy: {e}")
            self.cleanup()
            return False

    def stop(self):
        """Stop the daemon"""
        if not self.is_running():
            print("Superset Bridge is not running")
            return False

        pid = self.get_pid()
        print(f"Stopping Superset Bridge (PID: {pid})...")

        try:
            os.kill(pid, signal.SIGTERM)

            # Wait for process to stop
            import time
            for _ in range(30):  # Wait up to 30 seconds
                if not self.is_running():
                    print("Superset Bridge stopped successfully")
                    return True
                time.sleep(1)

            # Force kill if still running
            print("Force killing Superset Bridge...")
            os.kill(pid, signal.SIGKILL)
            self.cleanup()
            return True

        except ProcessLookupError:
            print("Process already stopped")
            self.cleanup()
            return True
        except Exception as e:
            print(f"Error stopping daemon: {e}")
            return False

    def restart(self):
        """Restart the daemon"""
        print("Restarting Superset Bridge...")
        self.stop()
        import time
        time.sleep(2)  # Brief pause
        return self.start()

    def status(self):
        """Check daemon status"""
        if self.is_running():
            pid = self.get_pid()
            print(f"Superset Bridge is running (PID: {pid})")

            # Try to get additional status info
            try:
                print(f"Listening on: {config.PROXY_HOST}:{config.PROXY_PORT}")
                print(f"Expected connection: host={config.AURORA_ENDPOINT}, port={config.PROXY_PORT}")
                print(f"Log file: superset-bridge.log")
            except Exception:
                pass

            return True
        else:
            print("Superset Bridge is not running")
            return False

    def is_running(self) -> bool:
        """Check if daemon is running"""
        try:
            pid = self.get_pid()
            if pid:
                os.kill(pid, 0)  # Check if process exists
                return True
        except (ProcessLookupError, FileNotFoundError, ValueError):
            pass
        return False

    def get_pid(self) -> int:
        """Get PID from PID file"""
        try:
            with open(self.pid_file, 'r') as f:
                return int(f.read().strip())
        except (FileNotFoundError, ValueError):
            return None

    def cleanup(self):
        """Clean up PID file"""
        try:
            os.unlink(self.pid_file)
        except FileNotFoundError:
            pass

    def signal_handler(self, signum, frame):
        """Handle termination signals"""
        logger.info(f"Received signal {signum}, shutting down...")
        self.running = False
        if self.proxy:
            asyncio.create_task(self.proxy.stop())
        self.cleanup()
        sys.exit(0)

    def daemonize(self):
        """Daemonize the process"""
        try:
            # First fork
            pid = os.fork()
            if pid > 0:
                sys.exit(0)  # Exit parent
        except OSError as e:
            logger.error(f"Fork #1 failed: {e}")
            sys.exit(1)

        # Change working directory and session
        os.chdir("/")
        os.setsid()
        os.umask(0)

        try:
            # Second fork
            pid = os.fork()
            if pid > 0:
                sys.exit(0)  # Exit parent
        except OSError as e:
            logger.error(f"Fork #2 failed: {e}")
            sys.exit(1)

        # Redirect standard file descriptors
        sys.stdout.flush()
        sys.stderr.flush()

        # Redirect to /dev/null
        with open('/dev/null', 'rb') as f:
            os.dup2(f.fileno(), sys.stdin.fileno())
        with open('/dev/null', 'ab') as f:
            os.dup2(f.fileno(), sys.stdout.fileno())
        with open('/dev/null', 'ab') as f:
            os.dup2(f.fileno(), sys.stderr.fileno())


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description="Superset Bridge Proxy Daemon")
    parser.add_argument('action', choices=['start', 'stop', 'restart', 'status', 'foreground'],
                       help='Daemon action to perform')
    parser.add_argument('--pid-file', default='/tmp/superset-bridge.pid',
                       help='PID file location')
    parser.add_argument('--log-level', default='INFO',
                       choices=['DEBUG', 'INFO', 'WARNING', 'ERROR'],
                       help='Log level')

    args = parser.parse_args()

    # Set log level
    logging.getLogger().setLevel(getattr(logging, args.log_level))

    daemon = SupersetBridgeDaemon(args.pid_file)

    if args.action == 'start':
        success = daemon.start(daemonize=True)
        sys.exit(0 if success else 1)
    elif args.action == 'stop':
        success = daemon.stop()
        sys.exit(0 if success else 1)
    elif args.action == 'restart':
        success = daemon.restart()
        sys.exit(0 if success else 1)
    elif args.action == 'status':
        success = daemon.status()
        sys.exit(0 if success else 1)
    elif args.action == 'foreground':
        # Run in foreground (no daemonization)
        success = daemon.start(daemonize=False)
        sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
