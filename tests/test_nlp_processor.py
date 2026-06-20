from hammer_cad_mcp.nlp.processor import CommandProcessor


def test_routes_dxf_line():
    command = CommandProcessor().parse("Draw a red line from (0, 0) to (10, 20) on layer walls")
    assert command.domain == "dxf"
    assert command.shape == "line"
    assert command.params["end"] == [10.0, 20.0, 0.0]
    assert command.color == "red"
    assert command.layer == "walls"


def test_routes_openscad_box():
    command = CommandProcessor().parse("Create a 10x20x30 box at (1, 2, 3)")
    assert command.domain == "openscad"
    assert command.params["size"] == [10.0, 20.0, 30.0]


def test_routes_circle():
    command = CommandProcessor().parse("Draw a blue circle at (4, 5) with radius 8")
    assert command.domain == "dxf"
    assert command.params["radius"] == 8

