
FROM python:3.12
ADD . /app
WORKDIR /app
RUN pip install --no-cache-dir .


CMD ["per_sample_report", "--help"]
