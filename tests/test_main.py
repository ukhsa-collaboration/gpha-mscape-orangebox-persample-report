"""Tests for main.py: the per_sample_report command and its exit codes."""

import sys

from modules import main


def run_command(monkeypatch, *args):
    # pretend the command was typed in a terminal, then run it and return its exit code
    monkeypatch.setattr(sys, "argv", ["per_sample_report", *args])
    return main.main()


def test_command_exits_0_and_writes_the_report(tmp_path, monkeypatch):
    output = tmp_path / "report.html"
    assert run_command(monkeypatch, "-i", str(tmp_path), "-s", "C-1", "-o", str(output)) == 0
    assert output.is_file()
    assert output.with_suffix(".log").is_file()


def test_command_exits_1_when_the_input_folder_does_not_exist(tmp_path, monkeypatch):
    # input folder does not exist so the pipeline will fail and report it as such
    output = tmp_path / "report.html"
    exit_code = run_command(monkeypatch, "-i", str(tmp_path / "no_such_folder"), "-s", "C-1", "-o", str(output))
    assert exit_code == 1
    assert "Input folder not found" in output.with_suffix(".log").read_text()
    assert not output.exists()  # no report for a sample we could not find


def test_command_creates_missing_output_folder(tmp_path, monkeypatch):
    output = tmp_path / "new_folder" / "report.html"  # this folder does not exist yet
    assert run_command(monkeypatch, "-i", str(tmp_path), "-s", "C-1", "-o", str(output)) == 0
    assert output.is_file()
    assert output.with_suffix(".log").is_file()
