FROM debian:bookworm-slim AS launcher
RUN apt-get update && apt-get install -y --no-install-recommends gcc libc6-dev
COPY launcher.c .
RUN gcc -O2 -static -Wall -Werror -o /launcher launcher.c

FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1
COPY --from=launcher /launcher /launcher
# The new volume of each submission takes over the owner of this directory.
RUN mkdir /work && chown 10001:10001 /work
WORKDIR /work
USER 10001:10001
ENTRYPOINT ["/launcher"]
