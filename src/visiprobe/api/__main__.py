import argparse

from .app import main

ap = argparse.ArgumentParser(description="VisiProbe JSON API and web frontend")
ap.add_argument("--host", default="127.0.0.1")
ap.add_argument("--port", type=int, default=8787)
a = ap.parse_args()
main(a.host, a.port)
