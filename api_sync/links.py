"""Parse the HTTP `Link` header used by GitHub (and many APIs) for pagination.

Example header:
  <https://api.github.com/x?page=2>; rel="next", <https://api.github.com/x?page=5>; rel="last"
Returns the URL whose rel is "next", or None on the last page.
Complexity: O(n) in header length.
"""
import re

_LINK = re.compile(r'<([^>]+)>\s*;\s*rel="([^"]+)"')


def next_link(header):
    if not header:
        return None
    for url, rel in _LINK.findall(header):
        if rel == "next":
            return url
    return None
