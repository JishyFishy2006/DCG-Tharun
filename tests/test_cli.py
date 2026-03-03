from __future__ import annotations

import pytest

from venue_finder.cli import build_parser, parse_category_ids, resolve_location_args


def test_cli_help_exits_zero(capsys: pytest.CaptureFixture[str]) -> None:
    parser = build_parser()
    with pytest.raises(SystemExit) as exc:
        parser.parse_args(["-h"])
    assert exc.value.code == 0
    captured = capsys.readouterr()
    assert "radius-miles" in captured.out


def test_cli_without_required_args_exits_two() -> None:
    parser = build_parser()
    with pytest.raises(SystemExit) as exc:
        resolve_location_args(parser, parser.parse_args([]))
    assert exc.value.code == 2


def test_parse_category_ids_rejects_unknown_values() -> None:
    with pytest.raises(ValueError):
        parse_category_ids("public_library,unknown_category")


def test_cli_accepts_explicit_city_and_state_flags() -> None:
    parser = build_parser()
    args = parser.parse_args(["--city", "Davis", "--state", "CA"])

    city, state = resolve_location_args(parser, args)

    assert city == "Davis"
    assert state == "CA"


def test_cli_accepts_multiword_city_with_explicit_flags() -> None:
    parser = build_parser()
    args = parser.parse_args(["--city", "San Francisco", "--state", "CA"])

    city, state = resolve_location_args(parser, args)

    assert city == "San Francisco"
    assert state == "CA"
