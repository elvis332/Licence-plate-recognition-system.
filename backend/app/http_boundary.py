"""Shared HTTP boundary helpers for the local pilot and loopback proxy."""
import os

def passwordless():
    return os.getenv("LPR_LOCAL_NO_AUTH","true").strip().lower() in ("true","1","yes")

def trusted_local_host(host, ports):
    # Exact authority matching defeats arbitrary Host/DNS-rebinding requests.
    if not host:
        return False
    return host.lower() in {f"{name}:{port}" for name in ("localhost","127.0.0.1") for port in ports}

def local_ports():
    return (int(os.getenv("LPR_API_PORT","8000")),int(os.getenv("LPR_WEB_PORT","5173")))

SECURITY_HEADERS={
    "X-Content-Type-Options":"nosniff",
    "X-Frame-Options":"DENY",
    "Referrer-Policy":"no-referrer",
    "Content-Security-Policy":"default-src 'self'; img-src 'self' data: blob:; style-src 'self'; script-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
}
