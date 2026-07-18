from flask import Flask, request, jsonify, render_template_string
from agent import run_agent

app = Flask(__name__)

HTML_PAGE = r"""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Water-Smart-Agent</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: 'Microsoft YaHei', sans-serif; background: #f0f4f8; min-height: 100vh; display: flex; justify-content: center; align-items: center; }
  .card { background: #fff; border-radius: 16px; padding: 40px; width: 520px; box-shadow: 0 4px 24px rgba(0,0,0,0.08); }
  h1 { font-size: 24px; color: #1a73e8; margin-bottom: 8px; }
  .sub { color: #888; font-size: 14px; margin-bottom: 24px; }
  label { font-weight: 600; color: #333; display: block; margin-bottom: 6px; }
  .row { display: flex; gap: 12px; margin-bottom: 24px; }
  input { flex: 1; padding: 10px 16px; border: 2px solid #e0e0e0; border-radius: 8px; font-size: 16px; outline: none; }
  input:focus { border-color: #1a73e8; }
  button { padding: 10px 28px; background: #1a73e8; color: #fff; border: none; border-radius: 8px; font-size: 16px; cursor: pointer; }
  button:hover { background: #1557b0; }
  .result { background: #f8fafc; border-radius: 12px; padding: 20px; display: none; }
  .result.show { display: block; }
  .badge { display: inline-block; padding: 4px 12px; border-radius: 20px; font-size: 13px; font-weight: 600; }
  .badge-ok { background: #e8f5e9; color: #2e7d32; }
  .badge-warn { background: #fff3e0; color: #e65100; }
  .badge-danger { background: #ffebee; color: #c62828; }
  .info-row { display: flex; justify-content: space-between; padding: 8px 0; border-bottom: 1px solid #eee; }
  .info-row:last-child { border: none; }
  .msg-box { background: #e3f2fd; border-left: 4px solid #1a73e8; padding: 12px 16px; border-radius: 4px; margin-top: 12px; font-size: 15px; color: #333; }
  .loading { text-align: center; color: #888; padding: 20px; }
  .error { color: #c62828; font-size: 14px; margin-top: 8px; }
</style>
</head>
<body>
<div class="card">
  <h1>Water-Smart-Agent</h1>
  <p class="sub">IoT数据 → AI预测 → 用户画像 → 触达决策</p>

  <label>输入设备 ID（1~1000）</label>
  <div class="row">
    <input id="deviceId" type="number" min="1" max="1000" value="1" placeholder="输入设备ID">
    <button onclick="query()">查询</button>
  </div>
  <p class="error" id="error"></p>
  <div class="loading" id="loading" style="display:none">加载中...</div>

  <div class="result" id="result">
    <div class="info-row"><span>设备ID</span><strong id="r_id">-</strong></div>
    <div class="info-row"><span>用户分群</span><span id="r_seg">-</span></div>
    <div class="info-row"><span>家庭画像</span><span id="r_family">-</span></div>
    <div class="info-row"><span>滤芯7天失效概率</span><span id="r_filter" class="badge">-</span></div>
    <div class="info-row"><span>故障概率</span><span id="r_fault" class="badge">-</span></div>
    <div class="info-row"><span>推荐触达渠道</span><strong id="r_channel">-</strong></div>
    <div class="msg-box" id="r_msg" style="display:none"></div>
  </div>
</div>

<script>
async function query() {
  const id = document.getElementById('deviceId').value;
  document.getElementById('error').textContent = '';
  document.getElementById('loading').style.display = 'block';
  document.getElementById('result').classList.remove('show');
  document.getElementById('r_msg').style.display = 'none';

  try {
    const resp = await fetch('/agent', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ device_id: parseInt(id) })
    });
    const data = await resp.json();
    if (data.error) {
      document.getElementById('error').textContent = '错误: ' + data.error;
      return;
    }
    document.getElementById('r_id').textContent = data.device_id;
    document.getElementById('r_seg').textContent = data.user_segment;
    document.getElementById('r_family').textContent = data.family_portrait;

    const fp = data.predictions.filter_fail_prob_7d;
    document.getElementById('r_filter').textContent = (fp * 100).toFixed(1) + '%';
    document.getElementById('r_filter').className = 'badge ' + (fp > 0.5 ? 'badge-danger' : fp > 0.2 ? 'badge-warn' : 'badge-ok');

    const ft = data.predictions.fault_prob_7d;
    document.getElementById('r_fault').textContent = (ft * 100).toFixed(1) + '%';
    document.getElementById('r_fault').className = 'badge ' + (ft > 0.5 ? 'badge-danger' : ft > 0.2 ? 'badge-warn' : 'badge-ok');

    document.getElementById('r_channel').textContent = data.action.channel || '无需触达';

    if (data.action.message) {
      document.getElementById('r_msg').textContent = '话术: ' + data.action.message;
      document.getElementById('r_msg').style.display = 'block';
    }

    document.getElementById('result').classList.add('show');
  } catch(e) {
    document.getElementById('error').textContent = '请求失败: ' + e.message;
  } finally {
    document.getElementById('loading').style.display = 'none';
  }
}
query();
</script>
</body>
</html>
"""

@app.route('/')
def index():
    return render_template_string(HTML_PAGE)

@app.route('/agent', methods=['POST'])
def agent_endpoint():
    data = request.json
    device_id = data.get('device_id')
    if not device_id:
        return jsonify({'error': 'device_id required'}), 400
    result = run_agent(device_id)
    return jsonify(result)

if __name__ == '__main__':
    print("Water-Smart-Agent 启动: http://localhost:5000")
    app.run(host='0.0.0.0', port=5000, debug=True)
