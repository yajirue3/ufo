import os
import json
import urllib.request
from flask import Flask, send_from_directory, request, jsonify

app = Flask(__name__, static_folder=".")

# ローカル動作用のメモリ内ランキング（Upstash未設定時のフォールバック）
MEMORY_RANKING = [
    {"name": "現場猫", "tiers": 5, "spent": 800},
    {"name": "重力への反逆者", "tiers": 3, "spent": 400},
]

UPSTASH_URL = os.environ.get("UPSTASH_REDIS_REST_URL")
UPSTASH_TOKEN = os.environ.get("UPSTASH_REDIS_REST_TOKEN")


def redis_request(command_path: str):
    if not UPSTASH_URL or not UPSTASH_TOKEN:
        return None
    req = urllib.request.Request(
        f"{UPSTASH_URL}/{command_path}",
        headers={"Authorization": f"Bearer {UPSTASH_TOKEN}"},
    )
    with urllib.request.urlopen(req, timeout=3) as res:
        return json.loads(res.read().decode("utf-8"))


@app.route("/")
def index():
    return send_from_directory(".", "index.html")


@app.route("/api/ranking", methods=["GET"])
def get_ranking():
    if UPSTASH_URL and UPSTASH_TOKEN:
        try:
            data = redis_request("zrevrange/jenga_ufo_ranking/0/9/WITHSCORES")
            result = []
            raw = data.get("result", [])
            for i in range(0, len(raw), 2):
                item = json.loads(raw[i])
                result.append(item)
            return jsonify(result)
        except Exception:
            pass

    sorted_list = sorted(
        MEMORY_RANKING, key=lambda x: (-x["tiers"], x["spent"])
    )[:10]
    return jsonify(sorted_list)


@app.route("/api/ranking", methods=["POST"])
def post_ranking():
    body = request.get_json(silent=True) or {}
    name = str(body.get("name", "名無しの建築家"))[:12].strip() or "名無しの建築家"
    tiers = max(0, int(body.get("tiers", 0)))
    spent = max(0, int(body.get("spent", 0)))

    entry = {"name": name, "tiers": tiers, "spent": spent}
    # 段数が高いほど上位、同段数なら溶かした金額が少ないほど上位
    score = tiers * 100000 - min(spent, 99999)

    if UPSTASH_URL and UPSTASH_TOKEN:
        try:
            member = urllib.parse.quote(json.dumps(entry, ensure_ascii=False))
            redis_request(f"zadd/jenga_ufo_ranking/{score}/{member}")
        except Exception:
            MEMORY_RANKING.append(entry)
    else:
        MEMORY_RANKING.append(entry)

    return jsonify({"status": "ok", "entry": entry})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=True)
