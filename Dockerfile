# Dockerfile
FROM python:3.10-slim

WORKDIR /app

# Install dependencies
COPY requirement.txt .
RUN pip install --no-cache-dir -r requirement.txt

# Copy application code
COPY mcp_server_temp.py .

# Expose port
EXPOSE 8000

# Run the application
CMD ["python", "mcp_server_temp.py"]