"""
Shared SSL context for IITB mail servers.
IITB runs older OpenSSL that rejects Python's modern-only cipher suites.
This context resolves SSLV3_ALERT_HANDSHAKE_FAILURE during TLS handshake.
"""

import ssl


def iitb_ssl_context() -> ssl.SSLContext:
    """
    Returns a permissive SSL context compatible with IITB's IMAP and SMTP servers.

    IITB's mail servers use older OpenSSL that cannot negotiate with Python's
    default modern-only cipher suite. This context lowers the cipher security
    level to DEFAULT:@SECLEVEL=1 and sets minimum TLS to 1.2.

    Certificate verification is disabled because IITB's internal CA is not
    in Python's default trust store, but the servers are known and trusted.

    Returns:
        ssl.SSLContext configured for IITB servers
    """
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    ctx.set_ciphers("DEFAULT:@SECLEVEL=1")
    return ctx
