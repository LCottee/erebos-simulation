# Prompt cache measurement

- Calls per mode: 50
- Model: Qwen 3 4B Instruct 2507 Q4_K_M
- Binary: llama-server from the installed llama.cpp package
- Hardware: RTX 3080 10 GB, `dev` tier, 8192-token context, 2 slots
- Pinned: p50 297 ms, p95 406 ms, mean 314 ms
- Unpinned: p50 282 ms, p95 407 ms, mean 317 ms
- Result: pinning did not produce a measurable latency improvement on this
  repeated strategist workload. The mean differed by about 3 ms in favour of
  pinning, while p50 was 15 ms worse.
