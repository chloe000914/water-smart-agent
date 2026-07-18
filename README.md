# Water-Smart-Agent

基于AI的净水器用户运营智能体原型。

## 功能
- 模拟IoT设备数据与CDP用户数据
- 使用生存分析(Cox)预测滤芯耗尽概率
- 使用XGBoost预测设备堵塞故障
- 结合用户画像（购买渠道、家庭画像、设备习惯）自动选择最优触达渠道并生成个性化话术
- DeepSeek-V4-Pro 大模型驱动千人千面话术生成
- 提供命令行和Web API两种交互方式

## 快速开始

### 1. 安装依赖
```bash
pip install -r requirements.txt
```

### 2. 配置 DeepSeek API Key（可选，不配置则使用模板话术）
```bash
# Linux/macOS
export DEEPSEEK_API_KEY="你的API Key"

# Windows CMD
set DEEPSEEK_API_KEY=你的API Key
```
或创建 `.env` 文件（参考 `.env.example`）：
```
DEEPSEEK_API_KEY=你的API Key
```

### 3. 生成模拟数据并训练模型
```bash
python src/data_simulator.py
python src/train_models.py
```

### 4. 运行 Agent
```bash
python src/agent.py                          # 命令行测试
python src/app.py                            # 启动 API 服务（可选）
curl -X POST localhost:5000/agent \
  -H "Content-Type: application/json" \
  -d '{"device_id":1}'                       # API 调用示例
```

## 项目结构
- data/ : 模拟数据存放
- models/ : 训练好的模型
- src/ : 源代码
  - data_simulator.py : 数据模拟
  - train_models.py : 模型训练脚本
  - agent.py : 决策Agent
  - app.py : Flask API

## 技术栈
Python, Pandas, Lifelines, XGBoost, Flask, DeepSeek API
