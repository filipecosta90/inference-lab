// SPDX-License-Identifier: Apache-2.0
// Prepared for Hopper; CUDA compilation and GPU execution remain unvalidated.
#include <cuda_runtime.h>
#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <vector>

#define CUDA(call) do { cudaError_t e = (call); if (e != cudaSuccess) { \
  std::fprintf(stderr, "%s:%d: %s\n", __FILE__, __LINE__, cudaGetErrorString(e)); \
  std::exit(1); } } while (0)

__global__ void copy_words(const uint32_t* src, uint32_t* dst, size_t count) {
    for (size_t i = size_t(blockIdx.x) * blockDim.x + threadIdx.x;
         i < count; i += size_t(blockDim.x) * gridDim.x) dst[i] = src[i];
}
__global__ void empty_kernel() {}

int main() {
    constexpr size_t bytes = 256ull * 1024 * 1024;
    constexpr size_t count = bytes / sizeof(uint32_t);
    constexpr int samples = 30, warmups = 20, launches = 1000;
    CUDA(cudaSetDevice(0)); // Select externally with CUDA_VISIBLE_DEVICES.
    cudaDeviceProp prop{};
    CUDA(cudaGetDeviceProperties(&prop, 0));
    if (prop.major != 9 || prop.minor != 0) {
        std::fprintf(stderr, "HOP-001 expects an approved SM90 device\n"); return 1;
    }
    if (bytes <= size_t(prop.l2CacheSize) * 4) {
        std::fprintf(stderr, "Copy buffer must exceed 4x L2\n"); return 1;
    }
    size_t free_bytes, total_bytes;
    CUDA(cudaMemGetInfo(&free_bytes, &total_bytes));
    if (free_bytes < bytes * 3) {
        std::fprintf(stderr, "Insufficient free memory plus headroom\n"); return 1;
    }
    int driver, runtime;
    CUDA(cudaDriverGetVersion(&driver)); CUDA(cudaRuntimeGetVersion(&runtime));
    std::printf("{\"kind\":\"environment\",\"sm\":90,\"driver\":%d,\"runtime\":%d,"
                "\"l2_bytes\":%d,\"buffer_bytes\":%zu,\"samples\":%d,\"warmups\":%d,"
                "\"launches_per_batch\":%d,\"seed\":17}\n",
                driver, runtime, prop.l2CacheSize, bytes, samples, warmups, launches);
    std::vector<uint32_t> host(count);
    for (size_t i = 0; i < count; ++i) host[i] = uint32_t(i) * 2654435761u + 17u;
    uint32_t *src, *dst;
    CUDA(cudaMalloc(reinterpret_cast<void**>(&src), bytes));
    CUDA(cudaMalloc(reinterpret_cast<void**>(&dst), bytes));
    CUDA(cudaMemcpy(src, host.data(), bytes, cudaMemcpyHostToDevice));
    CUDA(cudaMemset(dst, 0, bytes));
    cudaStream_t stream;
    CUDA(cudaStreamCreateWithFlags(&stream, cudaStreamNonBlocking));
    cudaEvent_t start, stop;
    CUDA(cudaEventCreate(&start)); CUDA(cudaEventCreate(&stop));
    int blocks = prop.multiProcessorCount * 32;
    for (int i = 0; i < warmups; ++i) {
        copy_words<<<blocks, 256, 0, stream>>>(src, dst, count);
        empty_kernel<<<1, 1, 0, stream>>>();
    }
    CUDA(cudaGetLastError()); CUDA(cudaStreamSynchronize(stream));
    for (int i = 0; i < samples; ++i) {
        CUDA(cudaEventRecord(start, stream));
        copy_words<<<blocks, 256, 0, stream>>>(src, dst, count);
        CUDA(cudaGetLastError());
        CUDA(cudaEventRecord(stop, stream)); CUDA(cudaEventSynchronize(stop));
        float ms;
        CUDA(cudaEventElapsedTime(&ms, start, stop));
        if (!(ms > 0)) { std::fprintf(stderr, "Invalid event duration\n"); return 1; }
        std::printf("{\"kind\":\"copy\",\"sample\":%d,\"ms\":%.9g,\"effective_GB_s\":%.9g}\n",
                    i, double(ms), double(bytes) * 2 / (double(ms) * 1e6));
    }
    CUDA(cudaMemcpy(host.data(), dst, bytes, cudaMemcpyDeviceToHost));
    for (size_t i = 0; i < count; ++i) {
        if (host[i] != uint32_t(i) * 2654435761u + 17u) {
            std::fprintf(stderr, "Copy mismatch at word %zu\n", i); return 1;
        }
    }
    using clock = std::chrono::steady_clock;
    for (int i = 0; i < samples; ++i) {
        CUDA(cudaEventRecord(start, stream));
        auto t0 = clock::now();
        for (int j = 0; j < launches; ++j) empty_kernel<<<1, 1, 0, stream>>>();
        auto t1 = clock::now();
        CUDA(cudaGetLastError());
        CUDA(cudaEventRecord(stop, stream)); CUDA(cudaEventSynchronize(stop));
        float ms;
        CUDA(cudaEventElapsedTime(&ms, start, stop));
        double host_us = std::chrono::duration<double, std::micro>(t1 - t0).count() / launches;
        auto t2 = clock::now();
        empty_kernel<<<1, 1, 0, stream>>>();
        CUDA(cudaGetLastError()); CUDA(cudaStreamSynchronize(stream));
        auto t3 = clock::now();
        double roundtrip_us = std::chrono::duration<double, std::micro>(t3 - t2).count();
        std::printf("{\"kind\":\"launch\",\"sample\":%d,\"host_enqueue_us\":%.9g,"
                    "\"stream_batch_us_per_launch\":%.9g,\"launch_sync_us\":%.9g}\n",
                    i, host_us, double(ms) * 1000 / launches, roundtrip_us);
    }
    std::printf("{\"kind\":\"correctness\",\"status\":\"passed\",\"words_checked\":%zu}\n", count);
    CUDA(cudaEventDestroy(start)); CUDA(cudaEventDestroy(stop));
    CUDA(cudaStreamDestroy(stream)); CUDA(cudaFree(dst)); CUDA(cudaFree(src));
    return 0;
}
