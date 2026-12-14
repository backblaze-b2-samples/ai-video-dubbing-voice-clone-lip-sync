import shutil
import subprocess
from pathlib import Path

import pytest

SETUP_SCRIPT = Path(__file__).resolve().parents[3] / "infra/gpu-vm/setup.sh"


@pytest.mark.parametrize("configuration", ["defaults", "overrides", "missing"])
def test_start_launches_uvicorn_with_gpu_environment(tmp_path, configuration):
    root = tmp_path / "repo"
    setup = root / "infra/gpu-vm/setup.sh"
    setup.parent.mkdir(parents=True)
    shutil.copyfile(SETUP_SCRIPT, setup)
    api = root / "services/api"
    uvicorn = api / ".venv/bin/uvicorn"
    uvicorn.parent.mkdir(parents=True)
    uvicorn.write_text(
        "#!/bin/bash\n"
        'test "$PPID" = "$EXPECTED_PARENT" || exit 90\n'
        'test "$PWD" = "$EXPECTED_API" || exit 91\n'
        'test "$*" = "main:app --host 127.0.0.1 --port 8000" || exit 92\n'
        'test "${HF_HOME-unset}" = "$EXPECTED_CACHE" || exit 93\n'
        'test "${TBDUB_PYTHON-unset}" = "$EXPECTED_PYTHON" || exit 94\n'
        'test "${TBDUB_CPU_OFFLOAD-unset}" = "$EXPECTED_OFFLOAD" || exit 95\n'
    )
    uvicorn.chmod(0o755)

    home = tmp_path / "home"
    home.mkdir()
    default_python = home / ".venvs/tbdub/bin/python"
    dotenv = root / ".env"
    cache, interpreter, offload = "/opt/hf-cache", "unset", "unset"
    if configuration == "defaults":
        default_python.parent.mkdir(parents=True)
        default_python.touch()
        interpreter, offload = str(default_python), "1"
        dotenv.write_text("TBDUB_CPU_OFFLOAD=1\n")
    elif configuration == "overrides":
        cache, interpreter, offload = "/custom/cache", "/custom/tbdub/python", "1"
        dotenv.write_text(f"HF_HOME={cache}\nTBDUB_PYTHON={interpreter}\nTBDUB_CPU_OFFLOAD=1\n")

    result = subprocess.run(
        ["bash", "-c", 'export EXPECTED_PARENT="$PPID"; exec bash "$1" start', "_", str(setup)],
        cwd=tmp_path,
        env={
            "HOME": str(home),
            "PATH": "/usr/bin:/bin",
            "EXPECTED_API": str(api),
            "EXPECTED_CACHE": cache,
            "EXPECTED_PYTHON": interpreter,
            "EXPECTED_OFFLOAD": offload,
        },
        capture_output=True,
        text=True,
        timeout=10,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout == ""
    if configuration == "missing":
        assert "warning" in result.stderr.lower()
        assert ".env" in result.stderr
    else:
        assert result.stderr == ""
    assert not (home / "dubbing-gpu-report").exists()
