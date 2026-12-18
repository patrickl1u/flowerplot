"""Named board shapes shared by the CLI and test matrix."""

from types import MappingProxyType

from .model import Board

CASES = MappingProxyType(
    {
        "10x14-partial": Board.from_pattern("""
        ...XXXXXXXXXXX
        ..........XXXX
        X...........XX
        X............X
        X.............
        X.............
        X.............
        X...........XX
        XXX........XXX
        XXXXX......XXX
    """),
        "3x3-full": Board((3, 3)),
        "7x13-partial": Board.from_pattern("""
        XXXXXXXXXX..X
        XXXXXXXXX...X
        XXXXXXX.....X
        .............
        ............X
        XXX........XX
        XXXXXXXX..XXX
    """),
        "8x8-partial": Board.from_pattern("""
        X...XXXX
        ....XXXX
        .....XXX
        ........
        ........
        X.......
        XXXX....
        XXXXXX.X
    """),
        "4x4-full": Board((4, 4)),
        "5x5-full": Board((5, 5)),
        "10x10-full": Board((10, 10)),
        "4x5-full": Board((4, 5)),
        "5x4-full": Board((5, 4)),
        "3x3-partial": Board.from_pattern("""
        X..
        ...
        ...
    """),
    }
)
