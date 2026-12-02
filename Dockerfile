FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HF_HOME=/models
WORKDIR /gather
COPY requirements.txt ./
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir -r requirements.txt
RUN useradd --uid 10001 --create-home gather && mkdir /data /models && chown gather:gather /data /models
COPY --chown=gather:gather start.py ./
COPY --chown=gather:gather src ./src
COPY --chown=gather:gather static ./static
COPY --chown=gather:gather config/workspace.json ./config/workspace.json
ENV PYTHONPATH=/gather/src KNOWLEDGE_DATA_DIR=/data CITATION_INDEX_DIR=/data/citation-index
USER gather
CMD ["python", "start.py", "--host", "0.0.0.0"]
