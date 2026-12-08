import http.client
from types import SimpleNamespace
from unittest.mock import Mock
from scripts import serve_frontend

def handler():
    h=object.__new__(serve_frontend.Handler)
    h.path="/api/cameras/1/frame.jpg"
    h.command="GET"
    h.headers={}
    h.send_response=Mock()
    h.send_header=Mock()
    h.end_headers=Mock()
    h.send_error=Mock()
    h.wfile=Mock()
    return h

def test_windows_downstream_abort_does_not_send_502(monkeypatch):
    conn=Mock()
    conn.getresponse.return_value=SimpleNamespace(status=200,read=lambda:b"jpeg",getheaders=lambda:[])
    monkeypatch.setattr(serve_frontend.http.client,"HTTPConnection",lambda *a,**kw:conn)
    h=handler()
    h.wfile.write.side_effect=ConnectionAbortedError(10053,"aborted")
    h.proxy_api()
    h.send_response.assert_called_once_with(200)
    h.send_error.assert_not_called()
    conn.close.assert_called_once()

def test_upstream_failure_reports_502_even_if_client_leaves(monkeypatch):
    conn=Mock()
    conn.request.side_effect=ConnectionRefusedError()
    monkeypatch.setattr(serve_frontend.http.client,"HTTPConnection",lambda *a,**kw:conn)
    h=handler()
    h.send_error.side_effect=ConnectionAbortedError(10053,"aborted")
    h.proxy_api()
    h.send_error.assert_called_once_with(502,"Backend API unavailable")
    h.send_response.assert_not_called()
    conn.close.assert_called_once()
