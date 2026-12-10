#!/bin/bash

# Superset Bridge Proxy - Complete Setup and Management Script
# This script provides everything needed to run the proxy 24/7

set -e  # Exit on any error

# Script configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Default configuration
PROXY_HOST="${PROXY_HOST:-localhost}"
PROXY_PORT="${PROXY_PORT:-3306}"
AURORA_PASSWORD="${AURORA_PASSWORD:-DEFAULT_PASSWORD}"
AURORA_ENDPOINT="${AURORA_ENDPOINT:-localhost}"
LOG_LEVEL="${LOG_LEVEL:-INFO}"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Helper functions
log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Check if running in container environment
check_environment() {
    if [[ -f "/test_tools/testset_lib/__init__.py" ]] || [[ -d "/test_tools/testset_lib" ]]; then
        log_info "Detected container environment (/test_tools)"
        export CONTAINER_ENV=true
    elif [[ "$PWD" == *"/test_tools"* ]]; then
        log_info "Detected test_tools directory structure"
        export CONTAINER_ENV=true
    else
        log_info "Detected local environment"
        export CONTAINER_ENV=false
    fi
}

# Check dependencies
check_dependencies() {
    log_info "Checking dependencies..."

    if ! command -v python3 &> /dev/null; then
        log_error "Python 3 is required but not installed"
        return 1
    fi

    if ! python3 -c "import psycopg2" &> /dev/null; then
        log_warning "psycopg2 not found, attempting to install..."
        pip install psycopg2-binary || {
            log_error "Failed to install psycopg2-binary"
            return 1
        }
    fi

    if ! python3 -c "import asyncio" &> /dev/null; then
        log_error "asyncio module not available (Python 3.7+ required)"
        return 1
    fi

    log_success "Dependencies check passed"
}

# Setup environment
setup_environment() {
    log_info "Setting up environment..."

    # Create .env file if it doesn't exist
    if [[ ! -f ".env" ]]; then
        log_info "Creating .env file from template..."
        cp .env.template .env
        log_warning "Please edit .env file with your actual Superset credentials"
    fi

    # Load .env if it exists
    if [[ -f ".env" ]]; then
        log_info "Loading environment from .env file..."
        set -a && source .env && set +a
    fi

    # Verify required environment variables
    local missing_vars=()

    if [[ -z "$SUPERSET_URL_EVN" && -z "$SUPERSET_URL_EVT" ]]; then
        missing_vars+=("SUPERSET_URL_EVN or SUPERSET_URL_EVT")
    fi

    if [[ -z "$EVEQA_USER" ]]; then
        missing_vars+=("EVEQA_USER")
    fi

    if [[ -z "$EVEQA_PASSWORD" ]]; then
        missing_vars+=("EVEQA_PASSWORD")
    fi

    if [[ ${#missing_vars[@]} -gt 0 ]]; then
        log_error "Missing required environment variables:"
        printf '%s\n' "${missing_vars[@]}"
        log_error "Please set these in your .env file or environment"
        return 1
    fi

    log_success "Environment setup complete"
}

# Install Python dependencies
install_dependencies() {
    log_info "Installing Python dependencies..."

    if [[ -f "requirements.txt" ]]; then
        pip install -r requirements.txt || {
            log_error "Failed to install Python dependencies"
            return 1
        }
        log_success "Python dependencies installed"
    else
        log_warning "requirements.txt not found, installing minimal dependencies..."
        pip install psycopg2-binary asyncio-mqtt aiofiles httpx || {
            log_error "Failed to install minimal dependencies"
            return 1
        }
    fi
}

# Start the proxy server
start_proxy() {
    local daemon_mode="$1"

    log_info "Starting Superset Bridge Proxy..."
    log_info "Configuration:"
    log_info "  Proxy Host: $PROXY_HOST"
    log_info "  Proxy Port: $PROXY_PORT"
    log_info "  Expected Client Host: $AURORA_ENDPOINT"
    log_info "  Expected Client Port: $PROXY_PORT"
    log_info "  Expected Username: postgres"
    log_info "  Expected Database: postgres"
    log_info "  Expected Password: $AURORA_PASSWORD"

    if [[ "$daemon_mode" == "daemon" ]]; then
        log_info "Starting in daemon mode (background)..."
        ./superset-bridge start
    else
        log_info "Starting in foreground mode..."
        log_info "Press Ctrl+C to stop"
        ./superset-bridge foreground
    fi
}

# Test the proxy
test_proxy() {
    log_info "Testing proxy connection..."

    if ! ./superset-bridge status; then
        log_error "Proxy is not running"
        return 1
    fi

    log_info "Running test suite..."
    python3 test_client.py

    if [[ $? -eq 0 ]]; then
        log_success "Proxy test completed successfully"
    else
        log_warning "Some tests failed - check logs for details"
    fi
}

# Show status
show_status() {
    echo
    log_info "=== Superset Bridge Proxy Status ==="

    ./superset-bridge status

    echo
    log_info "=== Configuration ==="
    echo "Proxy listening on: $PROXY_HOST:$PROXY_PORT"
    echo "Client should connect to: $AURORA_ENDPOINT:$PROXY_PORT"
    echo "Expected credentials: user=postgres, password=$AURORA_PASSWORD, database=postgres"

    echo
    log_info "=== Log Files ==="
    if [[ -f "superset-bridge.log" ]]; then
        echo "Main log: superset-bridge.log ($(wc -l < superset-bridge.log) lines)"
        echo "Recent log entries:"
        tail -5 superset-bridge.log | sed 's/^/  /'
    else
        echo "No log file found"
    fi

    echo
    log_info "=== Process Information ==="
    if pgrep -f "superset_bridge_daemon.py" > /dev/null; then
        ps aux | grep -v grep | grep superset_bridge_daemon.py | sed 's/^/  /'
    else
        echo "No proxy processes running"
    fi
}

# Stop the proxy
stop_proxy() {
    log_info "Stopping Superset Bridge Proxy..."
    ./superset-bridge stop
}

# Show help
show_help() {
    cat << EOF

Superset Bridge Proxy - Complete Management Script

USAGE:
    $0 <command> [options]

COMMANDS:
    setup           - Complete setup (dependencies, environment, install)
    start           - Start proxy in foreground mode
    start-daemon    - Start proxy as background daemon (24/7 mode)
    stop            - Stop the proxy daemon
    restart         - Restart the proxy daemon
    status          - Show proxy status and configuration
    test            - Test proxy connection and functionality
    logs            - Show recent log entries
    install         - Install Python dependencies only
    env             - Setup environment only
    help            - Show this help message

EXAMPLES:
    # Complete setup and start in foreground
    $0 setup && $0 start

    # Start as 24/7 background service
    $0 setup && $0 start-daemon

    # Check if running and test
    $0 status && $0 test

    # View logs
    $0 logs

    # Restart service
    $0 restart

ENVIRONMENT:
    Set these in .env file or environment:
    - SUPERSET_URL_EVN or SUPERSET_URL_EVT (required)
    - EVEQA_USER (required)
    - EVEQA_PASSWORD (required)
    - PROXY_HOST (default: localhost)
    - PROXY_PORT (default: 3306)
    - AURORA_PASSWORD (default: DEFAULT_PASSWORD)

CLIENT CONNECTION:
    Your applications should connect with these parameters:
    - Host: $AURORA_ENDPOINT
    - Port: $PROXY_PORT
    - User: postgres
    - Database: postgres
    - Password: $AURORA_PASSWORD

EOF
}

# Show recent logs
show_logs() {
    if [[ -f "superset-bridge.log" ]]; then
        log_info "Recent log entries (last 50 lines):"
        tail -50 superset-bridge.log
    else
        log_warning "No log file found"
    fi

    # Also show any Python error logs
    if [[ -f "error.log" ]]; then
        echo
        log_info "Recent errors:"
        tail -20 error.log
    fi
}

# Main command handling
case "${1:-help}" in
    setup)
        check_environment
        check_dependencies
        setup_environment
        install_dependencies
        log_success "Setup complete! Use '$0 start' or '$0 start-daemon' to run the proxy"
        ;;

    start)
        check_environment
        setup_environment
        start_proxy "foreground"
        ;;

    start-daemon)
        check_environment
        setup_environment
        start_proxy "daemon"
        ;;

    stop)
        stop_proxy
        ;;

    restart)
        stop_proxy
        sleep 2
        check_environment
        setup_environment
        start_proxy "daemon"
        ;;

    status)
        show_status
        ;;

    test)
        test_proxy
        ;;

    logs)
        show_logs
        ;;

    install)
        install_dependencies
        ;;

    env)
        setup_environment
        ;;

    help|--help|-h)
        show_help
        ;;

    *)
        log_error "Unknown command: $1"
        echo
        show_help
        exit 1
        ;;
esac
