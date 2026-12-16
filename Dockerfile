
# full image for per sample report
FROM python:3.14

ADD . /app
WORKDIR /app
RUN pip install --no-cache-dir .

# Nextflow will run the per_sample_report from it's own arguments described in the README and in main.py.
CMD ["per_sample_report", "--help"]
