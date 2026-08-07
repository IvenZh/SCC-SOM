FROM python:3.10-slim

WORKDIR /app

# 安装依赖（构建上下文为仓库根目录，故路径带 backend/）
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 拷贝后端代码
COPY backend/app ./app

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
