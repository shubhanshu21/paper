import os
import sys
import signal
import socket
import time
from app import create_app
from app.extensions import db
from app.services.websocket_service import socketio, init_socketio
from celery_worker import celery

app = create_app(os.getenv('FLASK_ENV', 'development'))
init_socketio(app)  # ✅ ENABLED WebSocket support

def shutdown_handler(signum, frame):
    try:
        print("Shutting down gracefully...")
    except Exception:
        pass
    try:
        db.session.remove()
    except Exception:
        pass
    try:
        celery.control.broadcast('shutdown')
    except Exception:
        pass
    try:
        socketio.stop()  # ✅ ENABLED WebSocket shutdown
    except Exception:
        pass
    try:
        sys.exit(0)
    except SystemExit:
        raise

signal.signal(signal.SIGTERM, shutdown_handler)
signal.signal(signal.SIGINT, shutdown_handler)

def check_port_in_use(port):
    """Check if a port is in use"""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.bind(('0.0.0.0', port))
            return False
    except OSError:
        return True

def kill_process_on_port(port):
    """Kill process using the specified port (Windows only)"""
    try:
        import subprocess
        import platform
        
        if platform.system() != "Windows":
            return False
            
        # Find process using the port
        result = subprocess.run(
            ['netstat', '-ano', '|', 'findstr', f':{port}'],
            capture_output=True, text=True, shell=True
        )
        
        if result.returncode != 0:
            return False
            
        lines = result.stdout.strip().split('\n')
        pids = set()
        
        for line in lines:
            parts = line.split()
            if len(parts) >= 5:
                pid = parts[-1]
                try:
                    pids.add(int(pid))
                except ValueError:
                    continue
        
        # Kill processes
        for pid in pids:
            try:
                subprocess.run(['taskkill', '/F', '/PID', str(pid)], 
                             check=True, capture_output=True)
                print(f"Killed process with PID {pid} using port {port}")
            except subprocess.CalledProcessError:
                continue
                
        return True
        
    except Exception:
        return False

if __name__ == '__main__':
    # Use only port 5000 - no automatic port switching
    port = 5000
    
    # Check if port 5000 is available
    if check_port_in_use(port):
        print(f"Error: Port {port} is already in use by another application.")
        print("Please close any other instances or kill the process using this port.")
        
        # Try to automatically kill the process on Windows
        if kill_process_on_port(port):
            print("Attempted to kill the process. Waiting 2 seconds...")
            import time
            time.sleep(2)
            
            # Check again
            if check_port_in_use(port):
                print(f"Port {port} is still in use. Please manually kill the process.")
                print("You can use: python scripts/kill_port.py {port}")
                sys.exit(1)
            else:
                print(f"Port {port} is now available. Starting server...")
        else:
            print(f"Could not automatically kill process on port {port}.")
            print("Please manually kill the process using:")
            print(f"  python scripts/kill_port.py {port}")
            print("Or on Windows:")
            print(f"  netstat -ano | findstr :{port}")
            print("  taskkill /PID <PID> /F")
            sys.exit(1)
    
    try:
        print(f"✅ Starting server with WebSocket support on port {port}...")
        app.config['PROPAGATE_EXCEPTIONS'] = True
        # Use socketio.run instead of app.run for WebSocket support
        socketio.run(app, host='127.0.0.1', port=port, debug=True, allow_unsafe_werkzeug=True)
    except OSError as e:
        if "10048" in str(e):
            print(f"Error: Port {port} is still in use by another application.")
            print("Please close any other instances or kill the process using this port.")
            print(f"Use: python scripts/kill_port.py {port}")
        else:
            print(f"Error starting server: {e}")
        sys.exit(1)
    except KeyboardInterrupt:
        print("\nServer stopped by user")
        sys.exit(0)
    except Exception as e:
        print(f"Unexpected error: {e}")
