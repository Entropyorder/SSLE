FROM python:3.11-slim-bookworm
ENV PYTHONUTF8=1 LANG=C.UTF-8
WORKDIR /app
COPY upstream/ /app/materials/
RUN mkdir -p /app/out
CMD ["/bin/bash"]
