from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from database import init_db
from routes import fabrics, ai, auth

app = FastAPI(title="面料采购开发数据库管理系统", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:4000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(fabrics.router)
app.include_router(ai.router)
app.include_router(auth.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}

if __name__ == "__main__":
    import uvicorn
    init_db()
    print("[server] 面料系统后端已启动")
    uvicorn.run(app, host="0.0.0.0", port=8000)
