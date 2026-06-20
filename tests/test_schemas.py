import pytest
from pydantic import ValidationError

from hammer_cad_mcp.schemas import Vec3


def test_vec3_rejects_non_positive_dimensions():
    with pytest.raises(ValidationError):
        Vec3(x=10, y=0, z=2)

