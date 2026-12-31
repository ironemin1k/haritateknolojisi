#pragma once
#include "gpu.h"
#include <deque>
#include <thread>

// Keep descriptor construction on the loading thread. Dawn owns the descriptor
// data after CreateRenderPipelineAsync returns and compiles it on its workers.
class PipelineBatch {
    struct Result {
        gpu::RenderPipeline pipeline;
        string error;
    };
    struct Job {
        gpu::Future future;
        gpu::RenderPipeline* target;
        shared_ptr<Result> result;
    };
    Renderer& r;
    deque<Job> jobs;
    const size_t limit;

    void collect(size_t i) {
        auto& job = jobs[i];
        if (r.instance.WaitAny(job.future, UINT64_MAX) != gpu::WaitStatus::Success)
            throw runtime_error("Waiting for a graphics pipeline failed");
        if (!job.result->pipeline)
            throw runtime_error("Creating a graphics pipeline failed: " + job.result->error);
        *job.target = move(job.result->pipeline);
        jobs.erase(jobs.begin() + i);
    }

public:
    explicit PipelineBatch(Renderer& renderer) : r(renderer),
        limit(clamp(thread::hardware_concurrency() / 2u, 1u, 4u)) {}
    // Targets are slots in a pre-sized array or members of the scene being built.
    // Only collect() touches them. Callbacks also survive an aborted load.
    void start(gpu::RenderPipeline& target, const gpu::RenderPipelineDescriptor& desc) {
        if (limit == 1) {
            target = r.device.CreateRenderPipeline(&desc);
            return;
        }
        if (jobs.size() >= limit) collect(0);
        auto result = make_shared<Result>();
        auto future = r.device.CreateRenderPipelineAsync(&desc, gpu::CallbackMode::WaitAnyOnly,
            [result](gpu::CreatePipelineAsyncStatus status, gpu::RenderPipeline pipeline, gpu::StringView message) {
                if (status == gpu::CreatePipelineAsyncStatus::Success) result->pipeline = move(pipeline);
                else result->error = string(string_view(message));
            });
        jobs.push_back({future, &target, move(result)});
    }
    void require(gpu::RenderPipeline& target) {
        if (target) return;
        for (size_t i = 0; i < jobs.size(); ++i)
            if (jobs[i].target == &target) return collect(i);
        throw runtime_error("Missing pipeline for automatic bind group layout");
    }
    void finish() {
        while (!jobs.empty()) collect(0);
    }
};
