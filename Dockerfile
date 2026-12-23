FROM python:3.12-slim
WORKDIR /jogo
COPY servidor.py ./
COPY site ./site
ENV PORT=8000 PYTHONUNBUFFERED=1
USER nobody
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s CMD ["python","-c","import os,urllib.request as u;u.urlopen('http://127.0.0.1:'+os.environ.get('PORT','8000')+'/saude',timeout=4)"]
CMD ["python","servidor.py"]
