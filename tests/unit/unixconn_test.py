import gc
import os
import socket
import tempfile
import warnings
from unittest import mock

import pytest

from docker.transport.unixconn import UnixHTTPConnection


@pytest.mark.skipif(
    not hasattr(socket, "AF_UNIX"),
    reason="Unix domain sockets are not supported on this platform",
)
class TestUnixHTTPConnection:
    def test_connect_closes_socket_on_failure_without_resource_warning(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            missing_sock = os.path.join(tmpdir, "missing.sock")
            conn = UnixHTTPConnection("http+unix://localhost", missing_sock, timeout=1)

            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always", ResourceWarning)
                with pytest.raises(OSError):
                    conn.connect()
                gc.collect()

            resource_warnings = [
                w for w in caught if issubclass(w.category, ResourceWarning)
            ]
            assert conn.sock is None
            assert resource_warnings == []

    @mock.patch("docker.transport.unixconn.socket.socket")
    def test_connect_closes_socket_on_settimeout_error(self, mock_socket_cls):
        fake_sock = mock.MagicMock()
        fake_sock.settimeout.side_effect = ValueError("invalid timeout")
        mock_socket_cls.return_value = fake_sock

        conn = UnixHTTPConnection("http+unix://localhost", "/tmp/docker.sock", timeout=-1)
        with pytest.raises(ValueError, match="invalid timeout"):
            conn.connect()

        fake_sock.close.assert_called_once_with()
        assert conn.sock is None

    def test_connect_sets_sock_on_success(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            sock_path = os.path.join(tmpdir, "docker.sock")
            server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            try:
                server.bind(sock_path)
                server.listen(1)
                conn = UnixHTTPConnection("http+unix://localhost", sock_path, timeout=5)
                conn.connect()
                try:
                    assert conn.sock is not None
                finally:
                    conn.close()
            finally:
                server.close()
