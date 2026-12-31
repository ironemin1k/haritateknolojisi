// Spectral detail for the Adriatic. The long heave shared with hulls
// remains analytic. Each eye sees the same wind waves and foam history.
#include "wild_parts.h"

namespace coast {
namespace {
constexpr uint32_t side=128, bands=3;
constexpr Extent3D area{side,side,bands};
}

void Wild::Impl::initOcean(){
    const auto stage=ShaderStage::Compute;
    BindGroupLayoutEntry out{};
    out.binding=2;
    out.visibility=stage;
    out.storageTexture.access=StorageTextureAccess::WriteOnly;
    out.storageTexture.format=TextureFormat::RGBA16Float;
    out.storageTexture.viewDimension=TextureViewDimension::e2DArray;
    const auto layout=layoutOf({bufferEntry(0,stage,BufferBindingType::Storage),
                                  textureEntry(1,stage),out,
                                  bufferEntry(3,stage,BufferBindingType::Uniform)});
    TextureDescriptor d{};
    d.size=area;
    d.format=TextureFormat::RGBA16Float;
    d.usage=TextureUsage::StorageBinding|TextureUsage::CopySrc;
    swell=device.CreateTexture(&d);
    d.usage=TextureUsage::TextureBinding|TextureUsage::CopyDst;
    oceanHistory=device.CreateTexture(&d);
    spectrumPass=buffer(side*side*bands*sizeof(glm::vec4),BufferUsage::Storage);
    oceanClock=buffer(sizeof(glm::vec4),BufferUsage::Uniform);
    BindGroupEntry e[4]{};
    e[0].buffer=spectrumPass;
    e[1].binding=1;
    e[1].textureView=oceanHistory.CreateView();
    e[2].binding=2;
    e[2].textureView=swell.CreateView();
    e[3].binding=3;
    e[3].buffer=oceanClock;
    BindGroupDescriptor g{};
    g.layout=layout;
    g.entryCount=4;
    g.entries=e;
    spectrumGroup=device.CreateBindGroup(&g);
    const auto module=shader({"sky","frame","spectrum"});
    rowTransform=compute(module,layout,"rows");
    columnTransform=compute(module,layout,"columns");
}

void Wild::Impl::evolveOcean(CommandEncoder& enc,double time){
    const double dt=time-oceanTime;
    const bool restart=oceanTime<0. || dt<0. || dt>.33;
    const glm::vec4 clock(float(clamp(dt,0.,.33)),restart?0.f:1.f,0.f,0.f);
    oceanTime=time;
    queue.WriteBuffer(oceanClock,0,&clock,sizeof(clock));
    auto pass=enc.BeginComputePass();
    const uint32_t offset=stride*WildView::Main;
    pass.SetPipeline(rowTransform);
    pass.SetBindGroup(0,depthGroup,1,&offset);
    pass.SetBindGroup(1,spectrumGroup);
    pass.DispatchWorkgroups(side,bands);
    pass.SetPipeline(columnTransform);
    pass.DispatchWorkgroups(side,bands);
    pass.End();
    TexelCopyTextureInfo from{},to{};
    from.texture=swell;
    to.texture=oceanHistory;
    enc.CopyTextureToTexture(&from,&to,&area);
}
} // namespace coast
