ARG ORIGINAL_IMAGE
ARG PATCHED_RUNTIME_IMAGE
FROM ${ORIGINAL_IMAGE} AS original
FROM ${PATCHED_RUNTIME_IMAGE}
# The base's source revision does not describe the original application tree.
LABEL org.opencontainers.image.revision="" io.bi.origin="security-rebuild-of-original-v3014"
USER root
COPY --from=original /workspace /original-workspace
# Preserve the entire original application tree; only its runtime is replaced.
# Rebuilding with a different dependency contract is deliberately rejected.
RUN diff /workspace/requirements.lock /original-workspace/requirements.lock && diff /workspace/pyproject.toml /original-workspace/pyproject.toml && rm -rf /workspace && mv /original-workspace /workspace
USER app
