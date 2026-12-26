"""Run the normal app with internet access refused inside its process.

Every attempt to reach another computer is blocked and written to offline_attempts.log. The only one you should
see is 192.0.2.1: the privacy badge asking the system for a route, which sends nothing. This blocks Python code
only. For a full test, turn off your Wi-Fi.

Run with: python -m checks.offline_server
"""
import ipaddress
import runpy
import socket
import sys

LOG = open("offline_attempts.log", "w", buffering=1)


def is_local(host):
    host = host.decode() if isinstance(host, bytes) else host
    if host in ("localhost", "", None):
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def block(event, args):
    if event in ("socket.connect", "socket.sendto", "socket.sendmsg"):
        host = args[1][0] if isinstance(args[1], tuple) else None
    elif event in ("socket.getaddrinfo", "socket.gethostbyname"):
        host = args[0]
    else:
        return
    if not is_local(host):
        LOG.write(f"{event} {host}\n")
        raise OSError(f"blocked by the offline test: {host}")


if __name__ == "__main__":
    sys.addaudithook(block)
    try:
        socket.create_connection(("huggingface.co", 443), 3)
        sys.exit("The block does not work")
    except OSError:
        print("Internet access is blocked for this program")
    LOG.write("--- app starts ---\n")
    runpy.run_module("medsearch.server", run_name="__main__")
