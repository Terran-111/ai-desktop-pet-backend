from os import environ
import requests
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from langchain_openai import ChatOpenAI
from langchain_core.tools import tool
# 【修正1】必须用 langgraph 的 create_react_agent
from langgraph.prebuilt import create_react_agent
from langgraph.checkpoint.memory import InMemorySaver
from langchain_core.messages import HumanMessage, AIMessageChunk
from dotenv import load_dotenv

load_dotenv()

# ================= 1. 配置区域 =================
SILICONFLOW_API_KEY = environ.get("SILICONFLOW_API_KEY") # 硅基流动
GAODE_API_KEY = environ.get("GAODE_API_KEY")             # 高德地图

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],  # 【修正2】直接允许所有方法，避免 403
    allow_headers=["*"],
)

# ================= 2. 定义工具 =================
@tool
def get_weather(city: str) -> str:
    """
    查询某个城市的天气。
    Args:
        city: 城市名称，例如 "洛阳" 或 "北京市"
    """
    try:
        # 1. 地理编码
        geo_url = f"https://restapi.amap.com/v3/geocode/geo?address={city}&key={GAODE_API_KEY}"
        geo_res = requests.get(geo_url).json()
        if not geo_res['geocodes']:
            return f"未找到城市：{city}"
        adcode = geo_res['geocodes'][0]['adcode']

        # 2. 查天气
        weather_url = f"https://restapi.amap.com/v3/weather/weatherInfo?city={adcode}&key={GAODE_API_KEY}&extensions=base"
        weather_res = requests.get(weather_url).json()
        
        if weather_res['status'] == '1' and weather_res['lives']:
            live = weather_res['lives'][0]
            return f"{live['city']}当前天气：{live['weather']}，气温：{live['temperature']}度，风向：{live['winddirection']}，风力：{live['windpower']}级"
        return "查询天气失败"
    except Exception as e:
        return f"接口调用出错: {str(e)}"

# ================= 3. 初始化模型与智能体 =================
llm = ChatOpenAI(
    model="deepseek-ai/DeepSeek-V3", 
    openai_api_key=SILICONFLOW_API_KEY,
    openai_api_base="https://api.siliconflow.cn/v1",
    temperature=0.1,
    streaming=True
)

# 【修正3】使用正确的方法创建 Agent
agent = create_react_agent(
    model=llm,
    tools=[get_weather], 
    checkpointer=InMemorySaver(),
)

# ================= 4. 核心逻辑 (共用) =================
async def run_agent_logic(question: str):
    config = {"configurable": {"thread_id": "1"}} 
    
    async for msg, metadata in agent.astream(
        input={"messages": [HumanMessage(content=question)]},
        config=config,
        stream_mode="messages", 
    ):
        if isinstance(msg, AIMessageChunk) and msg.content:
            yield msg.content

# ================= 5. 接口定义 =================

# 接口A: HTTP 流式接口 (用于网页测试)
@app.post("/api/chat")
async def chat(question: str):
    from fastapi.responses import StreamingResponse
    return StreamingResponse(
        run_agent_logic(question),
        media_type="text/event-stream"
    )

# 接口B: WebSocket 接口 (【关键】这是你的桌宠前端真正调用的接口)
# 注意：前端报错显示它是连 /chat，不是 /api/stream
@app.websocket("/chat")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    print("前端已连接 WebSocket") # 方便你调试看到连接成功
    try:
        while True:
            # 1. 接收前端发来的文本
            data = await websocket.receive_text()
            print(f"收到前端消息: {data}")
            
            # 2. 调用大模型并流式回传
            async for chunk in run_agent_logic(data):
                await websocket.send_text(chunk)
                
    except WebSocketDisconnect:
        print("前端断开了连接")
    except Exception as e:
        print(f"WebSocket 出错: {e}")

if __name__ == "__main__":
    import uvicorn
    # 检查 Key 是否存在
    if not SILICONFLOW_API_KEY or not GAODE_API_KEY:
        print("!!! 警告: 你的 .env 文件可能没配置好，Key 是空的 !!!")
    
    uvicorn.run(app, host="127.0.0.1", port=8000)