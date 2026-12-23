"""Shared configuration for the optional Playwright checks."""
import os
from time import monotonic

URL=os.getenv('PALEOSCOPE_URL','http://127.0.0.1:8765')
BROWSER=os.getenv('PALEOSCOPE_BROWSER','/usr/bin/brave-browser')


def wait_until(page,expression,arg=None,timeout=30000):
    # Playwright's wait_for_function uses eval, which the atlas CSP disallows.
    deadline=monotonic()+timeout/1000
    while not page.evaluate(expression,arg):
        if monotonic()>=deadline:
            raise AssertionError(f'Timed out waiting for {expression}')
        page.wait_for_timeout(75)
