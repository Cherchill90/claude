"""Minimaler Ollama-Ersatz für Tests: simuliert Streaming und Tool-Calls."""
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, obj, status=200):
        b = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path == "/api/tags":
            return self._send({"models": [{"name": "mock-tools:latest"}, {"name": "mock-notools:latest"}, {"name": "mock-vision:latest"}]})
        self._send({"error": "nf"}, 404)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/api/show":
            caps = ["completion", "vision"] if "vision" in body["model"] else ["completion", "tools"]
            return self._send({"capabilities": caps})
        imgs = sum(len(m.get("images", [])) for m in body["messages"])
        if imgs:
            sizes = [len(i) for m in body["messages"] for i in m.get("images", [])]
            return self._stream(body, [f"Ich sehe {imgs} Bild(er), Größe {max(sizes)} Zeichen."])
        if body["model"].startswith("mock-notools") and body.get("tools"):
            return self._send({"error": f"registry.ollama.ai/library/{body['model']} does not support tools"}, 400)
        last = body["messages"][-1]
        chunks = []
        if last["role"] == "tool":
            chunks = [{"message": {"role": "assistant", "content": "Ergebnis erhalten:\n\n```\n" + last["content"][:400] + "\n```"}}]
        elif body.get("tools") and "liste" in last["content"].lower():
            chunks = [{"message": {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": "list_directory", "arguments": {"path": ""}}}]}}]
        elif body.get("tools") and "befehl" in last["content"].lower():
            chunks = [{"message": {"role": "assistant", "content": "Ich führe den Befehl aus.", "tool_calls": [{"function": {"name": "run_command", "arguments": {"command": "echo hallo-aus-shell"}}}]}}]
        elif body.get("tools") and "raus" in last["content"].lower():
            chunks = [{"message": {"role": "assistant", "content": "", "tool_calls": [{"function": {"name": "read_file", "arguments": {"path": "/etc/passwd"}}}]}}]
        else:
            for w in ["Hallo! ", "Das ist ", "eine **Testantwort** ", f"(tools={'ja' if body.get('tools') else 'nein'})."]:
                chunks.append({"message": {"role": "assistant", "content": w}})
        self._emit(body, chunks)

    def _stream(self, body, words):
        self._emit(body, [{"message": {"role": "assistant", "content": w}} for w in words])

    def _emit(self, body, chunks):
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson")
        self.end_headers()
        for c in chunks:
            c.update(model=body["model"], done=False)
            self.wfile.write((json.dumps(c) + "\n").encode())
        self.wfile.write((json.dumps({"model": body["model"], "message": {"role": "assistant", "content": ""}, "done": True, "eval_count": 10, "eval_duration": 500000000}) + "\n").encode())


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1]) if len(sys.argv) > 1 else 11999), H).serve_forever()
