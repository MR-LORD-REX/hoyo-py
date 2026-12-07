"""Small convenience namespace; clients remain independently importable."""

from .games.hsr.client import HSRClient
from .games.hsr.enka_client import EnkaHSRClient


class Hoyo:
    """Construct HSR or EnkaHSR clients with the documented independent contracts."""

    HSR = HSRClient
    EnkaHSR = EnkaHSRClient
