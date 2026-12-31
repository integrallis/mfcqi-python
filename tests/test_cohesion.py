"""Tests for Lack of Cohesion of Methods (LCOM4)."""

from pathlib import Path

from mfcqi.metrics.cohesion import LackOfCohesionOfMethods

RELATED = """
    def a(self): return self.x + 1
    def b(self): return self.x + 2
"""
UNRELATED = """
    def c(self): return self.y + 1
    def d(self, v): return v + 1
"""


def _lcom(tmp_path: Path, code: str) -> float:
    (tmp_path / "module.py").write_text(code)
    return LackOfCohesionOfMethods().extract(tmp_path)


def test_methods_sharing_an_attribute_are_one_group(tmp_path: Path) -> None:
    assert _lcom(tmp_path, "class A:" + RELATED) == 1.0


def test_methods_sharing_nothing_are_separate_groups(tmp_path: Path) -> None:
    assert _lcom(tmp_path, "class A:" + UNRELATED) == 2.0
    assert _lcom(tmp_path, "class A:" + RELATED + UNRELATED) == 3.0


def test_calling_a_method_relates_caller_and_callee(tmp_path: Path) -> None:
    code = "class A:\n    def a(self): return self.b(1)\n    async def b(self, v): return v + 1\n"
    assert _lcom(tmp_path, code) == 1.0


def test_groups_merge_when_a_later_method_joins_them(tmp_path: Path) -> None:
    code = "class A:" + RELATED + UNRELATED.replace("return v + 1", "return self.x + self.y")
    assert _lcom(tmp_path, code) == 1.0


def test_accessors_relate_methods_but_are_not_groups(tmp_path: Path) -> None:
    code = """
class A:
    def get_x(self): return self.x
    def set_z(self, z): self.z = z
    def a(self): return self.get_x() + 1
    def b(self): return self.x + 2
"""
    assert _lcom(tmp_path, code) == 1.0


def test_methods_without_bearing_on_cohesion_are_ignored(tmp_path: Path) -> None:
    code = (
        "class A:"
        + RELATED
        + """
    def name(self): return "a"
    def stub(self):
        \"\"\"Docs.\"\"\"
        raise NotImplementedError
    def __len__(self): return 1 + 1
    def test_case(self): assert 1 + 1
    @staticmethod
    def s(v): return v + 1
    @classmethod
    def k(cls): return cls() or None
"""
    )
    assert _lcom(tmp_path, code) == 1.0


def test_name_mangled_methods_count(tmp_path: Path) -> None:
    code = "class A:" + RELATED + "    def __private(self): return 1 + 1\n"
    assert _lcom(tmp_path, code) == 2.0


def test_small_classes_do_not_dilute_an_incohesive_one(tmp_path: Path) -> None:
    small = "".join(f"class S{i}:\n    def a(self): return 1 + 1\n" for i in range(9))
    assert _lcom(tmp_path, small + "class A:" + UNRELATED) == 2.0
