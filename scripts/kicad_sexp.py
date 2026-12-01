"""Helpers for reading KiCad S-expressions."""

from sexpdata import Symbol


def children(node: list, name: str):
    tag = Symbol(name)
    return (part for part in node if isinstance(part, list) and part and part[0] == tag)
