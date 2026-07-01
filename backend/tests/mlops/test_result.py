import json

from app.src.mlops.shared.grader.result import RESULT_FILENAME, write_result


def test_write_creates_obfuscated_file(tmp_path):
    write_result({"status": "graded", "score": 0.5}, str(tmp_path))
    f = tmp_path / RESULT_FILENAME
    assert f.exists()
    assert json.loads(f.read_text()) == {"status": "graded", "score": 0.5}


def test_no_partial_file_left_behind(tmp_path):
    write_result({"a": 1}, str(tmp_path))
    assert not (tmp_path / (RESULT_FILENAME + ".part")).exists()


def test_creates_missing_dir(tmp_path):
    nested = tmp_path / "deep" / "sub123"
    write_result({"ok": True}, str(nested))
    assert (nested / RESULT_FILENAME).exists()


def test_obfuscated_name_is_not_guessable():
    # not a generic name an attacker would target
    assert RESULT_FILENAME not in ("result.json", "metadata.json", "output.json")
    assert RESULT_FILENAME.endswith(".json")
