from click.testing import CliRunner

from forge.cli import main


def test_help_lists_only_current_commands():
    result = CliRunner().invoke(main, ["--help"])
    assert result.exit_code == 0
    commands = result.output.split("Commands:\n", 1)[1].splitlines()
    assert [line.strip().split()[0] for line in commands if line.strip()] == ["build", "snapshot"]


def test_legacy_commands_are_rejected():
    for command in ("render", "preview", "enclosure"):
        result = CliRunner().invoke(main, [command])
        assert result.exit_code != 0
        assert f"No such command '{command}'" in result.output
