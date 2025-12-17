from os import environ
from fastapi.responses import StreamingResponse
from fastapi.websockets import WebSocket, WebSocketDisconnect
from langchain_openai import ChatOpenAI  # 使用 OpenAI 标准库连接硅基流动
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_core.messages import HumanMessage, AIMessageChunk
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.prebuilt import create_react_agent
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

# 加载 .env 环境变量
load_dotenv()

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ================= 配置区域 =================
# 1. 获取密钥 (从环境变量)
# 你需要在 .env 里填入: SILICONFLOW_API_KEY=sk-xxxx
SILICONFLOW_API_KEY = environ.get("SILICONFLOW_API_KEY") 
# 如果你用的是阿里的千问key，逻辑也是一样的，只是 base_url 不同

GAODE_API_KEY = environ.get("gaode_API_Key")

# 2. 初始化模型 (连接硅基流动)
# 硅基流动 Base URL: https://api.siliconflow.cn/v1
# 常用模型名: 
#   - deepseek-ai/DeepSeek-V3 (推荐)
#   - Qwen/Qwen2.5-72B-Instruct (如果你想用千问)
llm = ChatOpenAI(
    model="deepseek-ai/DeepSeek-V3", 
    openai_api_key=SILICONFLOW_API_KEY,
    openai_api_base="https://api.siliconflow.cn/v1", # 关键：指向硅基流动地址
    temperature=0.1,
    streaming=True
)

# 3. MCP Server 配置
# 【注意】请确保这个 URL 是你真实搭建的服务地址
mcp_servers = {
    "amap": {
        "transport": "sse",
        "url": f"https://mcp.amap.com/sse?key={GAODE_API_KEY}" 
    }
}
# ===========================================

async def run_agent_logic(question: str):
    """封装 Agent 逻辑"""
    async with MultiServerMCPClient(mcp_servers) as client:
        # 获取工具
        tools = await client.get_tools()
        
        sys_message = "你是一名AI助手，帮助用户使用高德地图工具获取信息。直接回答问题，不要输出 JSON 格式。"

        # 使用 LangGraph 构建 ReAct Agent
        agent = create_react_agent(
            model=llm,
            tools=tools,
            state_modifier=sys_message,
            checkpointer=InMemorySaver(),
        )

        config = {"configurable": {"thread_id": "1"}}

        # 流式输出处理
        async for msg, metadata in agent.astream(
            input={"messages": [HumanMessage(content=question)]},
            config=config,
            stream_mode="messages", 
        ):
            # 只提取 AI 回复的内容，过滤掉工具调用过程
            if isinstance(msg, AIMessageChunk) and msg.content:
                yield msg.content

@app.post("/api/chat")
async def chat(question: str):
    return StreamingResponse(
        run_agent_logic(question),
        media_type="text/event-stream"
    )

@app.websocket("/chat")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    try:
        while True:
            data = await websocket.receive_text()
            # 这里的逻辑是：收到消息 -> 处理 -> 流式回传
            async for chunk in run_agent_logic(data):
                await websocket.send_text(chunk)
    except WebSocketDisconnect:
        print("Websocket disconnected")
    except Exception as e:
        print(f"Websocket error: {e}")

if __name__ == "__main__":
    import uvicorn
    # 你的 .env 文件里必须要有 SILICONFLOW_API_KEY
    if not SILICONFLOW_API_KEY:
        print("警告：未找到 SILICONFLOW_API_KEY，请检查 .env 文件")
    
    uvicorn.run(app, host="127.0.0.1", port=8000)