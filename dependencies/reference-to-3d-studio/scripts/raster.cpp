// Triangle z-buffer for orthographic cameras. Coordinates use pixel edges.
#include <algorithm>
#include <cmath>
#include <cstdint>
extern "C" void draw(int w, int h, const float *q, const uint32_t *faces, int count,
                     float *z, const float *rgb, uint8_t *image) {
    for (int k=0; k<count; k++) {
        const uint32_t *f=faces+3*k;
        const float *a=q+3*f[0], *b=q+3*f[1], *c=q+3*f[2];
        float ax=a[0]-.5f, ay=a[1]-.5f;
        float bx=b[0]-a[0], by=b[1]-a[1], cx=c[0]-a[0], cy=c[1]-a[1];
        float det=bx*cy-cx*by;
        if(std::abs(det)<1e-10f) continue;
        int xmin=int(std::ceil(std::max(0.f,ax+std::min({0.f,bx,cx}))));
        int xmax=int(std::floor(std::min(float(w-1),ax+std::max({0.f,bx,cx}))));
        int ymin=int(std::ceil(std::max(0.f,ay+std::min({0.f,by,cy}))));
        int ymax=int(std::floor(std::min(float(h-1),ay+std::max({0.f,by,cy}))));
        for(int y=ymin;y<=ymax;y++) for(int x=xmin;x<=xmax;x++) {
            float u=((x-ax)*cy-(y-ay)*cx)/det;
            float v=((y-ay)*bx-(x-ax)*by)/det;
            float t=1-u-v;
            if(std::min({t,u,v}) < -1e-5f) continue;
            int j=y*w+x;
            float d=a[2]*t+b[2]*u+c[2]*v;
            if(d<=z[j]) continue;
            z[j]=d;
            if(rgb && image) for(int l=0;l<3;l++) {
                float val=t*rgb[3*f[0]+l]+u*rgb[3*f[1]+l]+v*rgb[3*f[2]+l];
                image[3*j+l]=(uint8_t)std::clamp(val+.5f,0.f,255.f);
            }
        }
    }
}
