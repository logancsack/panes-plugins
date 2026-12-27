"""A scripted stand-in for the Messages API, so the driver can be tested with no model call.

It answers POST /v1/messages with fixed computer-toolset turns in the documented
tool_use format, and records what the SDK sent back: the tools entry and every
tool_result (images saved to OUT_DIR). Run: python test/mock_api.py OUT_DIR
"""
import base64
import json
import pathlib
import struct
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

OUT = pathlib.Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
LOG = OUT / "mock-log.jsonl"
SAVE_AS = "C:\\Users\\Public\\Documents\\claude.txt"


def script(turn, w, h):
    c = [w // 2, h // 2]
    turns = [
        [("screenshot", {})],
        [("key", {"text": "super+r"}), ("wait", {"duration": 2}), ("type", {"text": "notepad"}),
         ("key", {"text": "Return"}), ("wait", {"duration": 3}), ("screenshot", {})],
        [("key", {"text": "super+Up"}), ("wait", {"duration": 1}), ("left_click", {"coordinate": c}),
         ("type", {"text": "Invoice 1042 approved\n"}), ("type", {"text": "Caf\u00e9 order: 2 cr\u00e8me br\u00fbl\u00e9e"}),
         ("key", {"text": "ctrl+s"}), ("wait", {"duration": 3}), ("screenshot", {})],
        [("type", {"text": SAVE_AS}), ("key", {"text": "Return"}), ("wait", {"duration": 3}),
         ("zoom", {"region": [0, 0, w // 2, h // 8]}), ("screenshot", {})],
        [("left_click", {"coordinate": c, "text": "shift"}), ("type", {"text": "SHOULD NOT APPEAR"})],
    ]
    return turns[turn] if turn < len(turns) else None


def png_size(data):
    raw = base64.b64decode(data)
    return struct.unpack(">II", raw[16:24])


class Handler(BaseHTTPRequestHandler):
    size = None
    images = 0

    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        msgs = body["messages"]
        thread = body.get("thread") or {}
        if thread.get("type") == "continue":  # the SDK's message threads: the server holds the history
            turn = int(thread["previous_message_id"].rsplit("_", 1)[1]) + 1
        else:
            turn = sum(1 for m in msgs if m["role"] == "assistant")
        record = {"turn": turn, "thread": thread, "path": self.path, "model": body.get("model"), "thinking": body.get("thinking"),
                  "tools": body.get("tools") if turn == 0 else None, "results": []}
        last = msgs[-1]
        if turn and isinstance(last["content"], list):
            for block in last["content"]:
                if block.get("type") != "tool_result":
                    continue
                parts = []
                content = block.get("content")
                for part in content if isinstance(content, list) else [{"type": "text", "text": content}]:
                    if part.get("type") == "image":
                        w, h = png_size(part["source"]["data"])
                        Handler.size = Handler.size or (w, h)
                        Handler.images += 1
                        name = f"{Handler.images:02d}-turn{turn}-{block['tool_use_id']}.png"
                        (OUT / name).write_bytes(base64.b64decode(part["source"]["data"]))
                        parts.append({"image": [w, h], "file": name})
                    else:
                        parts.append(part)
                record["results"].append({"id": block["tool_use_id"], "toolset_name": block.get("toolset_name"),
                                          "is_error": block.get("is_error", False), "content": parts})
        w, h = Handler.size or (0, 0)
        calls = script(turn, w, h)
        if calls is None:
            content, stop = [{"type": "text", "text": f"Saved {SAVE_AS}."}], "end_turn"
        else:
            content = [{"type": "tool_use", "id": f"toolu_t{turn}_{i}", "name": n, "input": inp,
                        "toolset_name": "computer"} for i, (n, inp) in enumerate(calls)]
            stop = "tool_use"
        record["sent"] = content
        with LOG.open("a") as f:
            f.write(json.dumps(record) + "\n")
        reply = {"id": f"msg_mock_{turn}", "type": "message", "role": "assistant", "model": body.get("model"),
                 "content": content, "stop_reason": stop, "stop_sequence": None,
                 "usage": {"input_tokens": 0, "output_tokens": 0}}
        data = json.dumps(reply).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


ThreadingHTTPServer(("127.0.0.1", 8932), Handler).serve_forever()
