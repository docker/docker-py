import json
import os
import tempfile
import unittest
from unittest import mock

import pytest

import docker
from docker.constants import DEFAULT_NPIPE, DEFAULT_UNIX_SOCKET, IS_WINDOWS_PLATFORM
from docker.context import Context, ContextAPI
from docker.context.config import get_context_dir, get_meta_dir, get_meta_file


class BaseContextTest(unittest.TestCase):
    @pytest.mark.skipif(
        IS_WINDOWS_PLATFORM, reason='Linux specific path check'
    )
    def test_url_compatibility_on_linux(self):
        c = Context("test")
        assert c.Host == DEFAULT_UNIX_SOCKET[5:]

    @pytest.mark.skipif(
        not IS_WINDOWS_PLATFORM, reason='Windows specific path check'
    )
    def test_url_compatibility_on_windows(self):
        c = Context("test")
        assert c.Host == DEFAULT_NPIPE

    def test_fail_on_default_context_create(self):
        with pytest.raises(docker.errors.ContextException):
            ContextAPI.create_context("default")

    def test_default_in_context_list(self):
        found = False
        ctx = ContextAPI.contexts()
        for c in ctx:
            if c.Name == "default":
                found = True
        assert found is True

    def test_get_current_context(self):
        assert ContextAPI.get_current_context().Name == "default"

    def test_https_host(self):
        c = Context("test", host="tcp://testdomain:8080", tls=True)
        assert c.Host == "https://testdomain:8080"

    def test_context_inspect_without_params(self):
        ctx = ContextAPI.inspect_context()
        assert ctx["Name"] == "default"
        assert ctx["Metadata"]["StackOrchestrator"] == "swarm"
        assert ctx["Endpoints"]["docker"]["Host"] in (
            DEFAULT_NPIPE,
            DEFAULT_UNIX_SOCKET[5:],
        )


class ContextDirTest(unittest.TestCase):
    def _env_without_docker_config(self):
        return {k: v for k, v in os.environ.items() if k != "DOCKER_CONFIG"}

    def test_get_context_dir_without_config_json(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with mock.patch.dict(
                os.environ, self._env_without_docker_config(), clear=True
            ), mock.patch(
                "docker.context.config.home_dir", return_value=tmpdir
            ):
                assert get_context_dir() == os.path.join(
                    tmpdir, ".docker", "contexts"
                )

    def test_get_context_dir_from_docker_config_env_without_config_json(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            home = os.path.join(tmpdir, "home")
            custom_cfg = os.path.join(tmpdir, "custom-docker")
            os.makedirs(os.path.join(home, ".docker"))
            os.makedirs(custom_cfg)
            # DOCKER_CONFIG takes precedence over ~/.docker/config.json
            with open(os.path.join(home, ".docker", "config.json"), "w") as f:
                json.dump({}, f)

            with mock.patch.dict(
                os.environ, {"DOCKER_CONFIG": custom_cfg}
            ), mock.patch(
                "docker.context.config.home_dir", return_value=home
            ):
                assert get_context_dir() == os.path.join(
                    custom_cfg, "contexts"
                )

    def test_get_context_dir_empty_docker_config_env_falls_back_to_home(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with mock.patch.dict(
                os.environ, {"DOCKER_CONFIG": ""}
            ), mock.patch(
                "docker.context.config.home_dir", return_value=tmpdir
            ):
                assert get_context_dir() == os.path.join(
                    tmpdir, ".docker", "contexts"
                )

    def test_get_context_dir_ignores_legacy_dockercfg(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with open(os.path.join(tmpdir, ".dockercfg"), "w") as f:
                f.write("{}")
            with mock.patch.dict(
                os.environ, self._env_without_docker_config(), clear=True
            ), mock.patch(
                "docker.context.config.home_dir", return_value=tmpdir
            ):
                assert get_context_dir() == os.path.join(
                    tmpdir, ".docker", "contexts"
                )

    def test_contexts_found_without_config_json(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            with mock.patch.dict(
                os.environ, self._env_without_docker_config(), clear=True
            ), mock.patch(
                "docker.context.config.home_dir", return_value=tmpdir
            ):
                meta_dir = get_meta_dir("myctx")
                os.makedirs(meta_dir)
                meta = {
                    "Name": "myctx",
                    "Metadata": {},
                    "Endpoints": {
                        "docker": {
                            "Host": "unix:///tmp/custom.sock",
                            "SkipTLSVerify": True,
                        }
                    },
                }
                with open(get_meta_file("myctx"), "w") as f:
                    json.dump(meta, f)

                names = [c.Name for c in ContextAPI.contexts()]
                assert "myctx" in names

                ctx = ContextAPI.get_context("myctx")
                assert ctx is not None
                assert ctx.Name == "myctx"
                assert ctx.Host == "unix:///tmp/custom.sock"

                params = ContextAPI.kwargs_from_context(name="myctx")
                assert params == {"base_url": "unix:///tmp/custom.sock"}

    def test_create_and_load_context_with_docker_config_without_config_json(
        self,
    ):
        with tempfile.TemporaryDirectory() as tmpdir:
            with mock.patch.dict(os.environ, {"DOCKER_CONFIG": tmpdir}):
                ContextAPI.create_context(
                    "envctx", host="tcp://127.0.0.1:2375"
                )
                assert os.path.isfile(get_meta_file("envctx"))
                assert get_meta_file("envctx").startswith(tmpdir)

                ctx = ContextAPI.get_context("envctx")
                assert ctx is not None
                assert ctx.Name == "envctx"
                assert any(c.Name == "envctx" for c in ContextAPI.contexts())
