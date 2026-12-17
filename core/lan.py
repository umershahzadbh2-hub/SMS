"""Helpers for LAN mode (several PCs using the exe running on one main PC)."""
import socket

LOCAL_ADDRESSES = {"127.0.0.1", "::1", "localhost"}


def is_local_request(request):
    """True when the request comes from the PC the exe is running on."""
    return request.META.get("REMOTE_ADDR", "") in LOCAL_ADDRESSES


def lan_ip():
    """This PC's address on the local network (e.g. 192.168.1.5), or None."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("10.255.255.255", 1))  # no packet is actually sent
            ip = probe.getsockname()[0]
        return None if ip.startswith("127.") else ip
    except OSError:
        return None
