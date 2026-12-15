Write the sandbox runner of an online code judge in Python with the Docker SDK. Follow these rules:
- New container for every compile and every test case, always removed afterwards.
- No network, non-root user, read-only filesystem, all capabilities dropped, no-new-privileges, and limits on CPU, time, memory, processes and output. Enforce the output limit while streaming.
- The runner is itself in a container, so don't bind-mount its own paths. Use a temporary named volume per submission, mounted read-only for runs.
- Send input through stdin. Expected output never enters a sandbox.
- Detect Memory Limit Exceeded from the OOM state or the language's out-of-memory error, not exit code 137 alone.
