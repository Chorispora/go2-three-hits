#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#include <cstdio>
#include <cstring>
// Render from immutable topology and the measured rigid transforms at a tick.
static id<MTLDevice> dev;
static id<MTLCommandQueue> cq;
static id<MTLBuffer> vb, ib, parameters;
static id<MTLRenderPipelineState> ps[2];
static id<MTLDepthStencilState> ds;
static id<MTLTexture> shadowMap, color, resolved, zbuf;
static int width, height, count;
static id<MTLTexture> texture(int w,int h,MTLPixelFormat format,int samples,bool shared=false){
 MTLTextureDescriptor* td=[MTLTextureDescriptor texture2DDescriptorWithPixelFormat:format width:w height:h mipmapped:NO];
 if(samples>1){td.textureType=MTLTextureType2DMultisample;td.sampleCount=samples;}
 td.usage=MTLTextureUsageRenderTarget|MTLTextureUsageShaderRead;
 td.storageMode=shared?MTLStorageModeShared:MTLStorageModePrivate;
 return [dev newTextureWithDescriptor:td];
}
extern "C" int init_film(const char* source, int w, int h) {
 @autoreleasepool {
 width=w; height=h;
 dev=MTLCreateSystemDefaultDevice();
 if(!dev)return 1;
 cq=[dev newCommandQueue];
 NSError *err=nil;
 NSString* code=[NSString stringWithContentsOfFile:[NSString stringWithUTF8String:source] encoding:NSUTF8StringEncoding error:&err];
 id<MTLLibrary> lib=[dev newLibraryWithSource:code options:nil error:&err];
 if(!lib){NSLog(@"%@",err);return 2;}
 for(int i=0;i<2;i++) {
  MTLRenderPipelineDescriptor *desc=[[MTLRenderPipelineDescriptor alloc] init];
  desc.vertexFunction=[lib newFunctionWithName:i?@"mainVertex":@"shadowVertex"];
  desc.depthAttachmentPixelFormat=MTLPixelFormatDepth32Float;
  if(i){
   desc.fragmentFunction=[lib newFunctionWithName:@"shade"];
   desc.colorAttachments[0].pixelFormat=MTLPixelFormatRGBA8Unorm;
   desc.rasterSampleCount=4;
  }
  ps[i]=[dev newRenderPipelineStateWithDescriptor:desc error:&err];
  if(!ps[i]){NSLog(@"%@",err);return 3;}
 }
 MTLDepthStencilDescriptor *depth=[[MTLDepthStencilDescriptor alloc] init];
 depth.depthCompareFunction=MTLCompareFunctionLess;depth.depthWriteEnabled=YES;
 ds=[dev newDepthStencilStateWithDescriptor:depth];
 shadowMap=texture(3072,3072,MTLPixelFormatDepth32Float,1);
 zbuf=texture(w,h,MTLPixelFormatDepth32Float,4);
 color=texture(w,h,MTLPixelFormatRGBA8Unorm,4);
 resolved=texture(w,h,MTLPixelFormatRGBA8Unorm,1,true);
 parameters=[dev newBufferWithLength:16384 options:MTLResourceStorageModeShared];
 return 0;
 }
}
extern "C" void geometry(float *verts,int n,unsigned *faces,int m) {
 @autoreleasepool {
 vb=[dev newBufferWithBytes:verts length:n*32 options:MTLResourceStorageModeShared];
 ib=[dev newBufferWithBytes:faces length:m*4 options:MTLResourceStorageModeShared]; count=m;
 }
}
extern "C" int frame(float *p,unsigned char* out) {
 @autoreleasepool {
 memcpy(parameters.contents,p,16384);
 id<MTLCommandBuffer> cmd=[cq commandBuffer];
 for(int scene=0;scene<2;scene++) {
  MTLRenderPassDescriptor *pass=[MTLRenderPassDescriptor renderPassDescriptor];
  pass.depthAttachment.texture=scene?zbuf:shadowMap;
  pass.depthAttachment.loadAction=MTLLoadActionClear;
  pass.depthAttachment.clearDepth=1;
  pass.depthAttachment.storeAction=scene?MTLStoreActionDontCare:MTLStoreActionStore;
  if(scene) {
   pass.colorAttachments[0].texture=color;
   pass.colorAttachments[0].loadAction=MTLLoadActionClear;
   pass.colorAttachments[0].clearColor=MTLClearColorMake(.27,.33,.41,1);
   pass.colorAttachments[0].storeAction=MTLStoreActionMultisampleResolve;
   pass.colorAttachments[0].resolveTexture=resolved;
  }
  id<MTLRenderCommandEncoder> en=[cmd renderCommandEncoderWithDescriptor:pass];
  [en setRenderPipelineState:ps[scene]];
  [en setDepthStencilState:ds];
  [en setVertexBuffer:vb offset:0 atIndex:0];
  [en setVertexBuffer:parameters offset:0 atIndex:1];
  if(scene) {
   [en setFragmentBuffer:parameters offset:0 atIndex:1];
   [en setFragmentTexture:shadowMap atIndex:0];
  }else [en setDepthBias:0.00008 slopeScale:1.4 clamp:.001];
  [en drawIndexedPrimitives:MTLPrimitiveTypeTriangle indexCount:count indexType:MTLIndexTypeUInt32 indexBuffer:ib indexBufferOffset:0];
  [en endEncoding];
 }
 [cmd commit]; [cmd waitUntilCompleted];
 if(cmd.status==MTLCommandBufferStatusError){NSLog(@"%@",cmd.error);return 1;}
 [resolved getBytes:out bytesPerRow:width*4 fromRegion:MTLRegionMake2D(0,0,width,height) mipmapLevel:0];
 return 0;
 }
}
