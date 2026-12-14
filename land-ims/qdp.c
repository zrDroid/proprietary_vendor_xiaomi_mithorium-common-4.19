/* V053 legacy 3GPP IMS provisioning, entered only via the paired RIL gate. */
typedef unsigned char u8;
typedef unsigned int u32;
typedef unsigned long usize;
typedef unsigned long uptr;
#define U32(x) (*(u32 *)(void *)(x))
#define DIR "/data/vendor/radio"
extern int new_builder(void *, u32 *, u32 *, u32, u32);
typedef int (*Send)(void*,u32,const void*,u32,void*,u32,u32);
typedef int (*Prop)(const char*,char*,const char*);
static long sys(long n,long a,long b,long c,long d) {
 register long x8 asm("x8")=n,x0 asm("x0")=a,x1 asm("x1")=b,x2 asm("x2")=c,x3 asm("x3")=d;
 asm volatile("svc #0" : "+r"(x0) : "r"(x8),"r"(x1),"r"(x2),"r"(x3) : "memory","cc");
 return x0;
}
static int same(const u8 *a,const char*b) {
 while(*a && *a==(u8)*b){++a;++b;} return *a==(u8)*b;
}
static int ims(const u8*p) {
 return (p[0]=='i'||p[0]=='I')&&(p[1]=='m'||p[1]=='M')&&(p[2]=='s'||p[2]=='S')&&!p[3];
}
static int live(uptr b) {
 u8 v[96]={0};
 Prop prop=(Prop)(b+0x25bb0);
 if(prop("gsm.sim.state",(char*)v,"")<=0||!same(v,"LOADED,ABSENT"))return 0;
 int n=prop("gsm.version.baseband",(char*)v,"");
 if(n<=0||n>=(int)sizeof(v))return 0;
 const char tail[]="-V053";
 for(int i=0;i+5<=n;++i){
  if(v[i]==tail[0]&&v[i+1]==tail[1]&&v[i+2]==tail[2]&&v[i+3]==tail[3]&&v[i+4]==tail[4]
    &&(!v[i+5]||v[i+5]==','))return 1;
 }
 return 0;
}
static void *client(uptr b){return **(void***)(b+0x2a5c8);}
static int q(uptr b,void *h,u32 msg,u8 *req,u32 reqn,u8 *r,u32 rn) {
 for(u32 i=0;i<rn;++i)r[i]=0;
 return !((Send)(b+0x25c50))(h,msg,req,reqn,r,rn,10000)&&!U32(r)&&!U32(r+4);
}
static int primary(uptr b,void*h) {
 _Alignas(8) u8 r[16];
 return h&&h==client(b)&&q(b,h,0xb0,0,0,r,sizeof(r))&&r[8]&&U32(r+12)==1&&h==client(b);
}
static int good(u8*r) {
 return r[0x54]&&ims(r+0x55)&&r[0x3e0]&&r[0x3e1]==1&&r[0x3c]&&U32(r+0x40)==3
  &&r[0x3d8]&&!r[0x3d9];
}
static int claim(void) {
 // Existing radio data directory; atomically reserve before a persistent send.
 // No automatic resend/cleanup after a result which could have been committed.
 const long flags=524288|32768; // O_CLOEXEC | O_NOFOLLOW
 long dir=sys(56,-100,(long)DIR,16384|flags,0);
 if(dir<0)return 0;
 long fd=sys(56,dir,(long)"land-v053-ims-create.claim",1|64|128|flags,0600);
 int ok=fd>=0&&!sys(82,fd,0,0,0)&&!sys(82,dir,0,0,0);
 if(fd>=0)sys(57,fd,0,0,0);
 sys(57,dir,0,0,0);
 return ok;
}
int scoped(uptr b,void *params,const u8 **p,u32 selector,u32 cls){
 if(selector!=0x4c41)return 0;
 if(cls!=1||!p||!p[2]||!ims(p[2])||!p[6]||!p[7]||!same(p[6],"IPV4V6")||
    !same(p[7],"IPV4V6")||!live(b))return 3;
 _Alignas(8) u8 response[14300];
 _Alignas(8) u8 request[184]={1}; /* 3GPP type valid */
 u8 seen[256]={0};
 u32 index=~0U,pdn=~0U;
 void *h=client(b);
 if(!primary(b,h)||!q(b,h,0x2a,request,sizeof(request),response,sizeof(response)))return 3;
 u32 count=U32(response+8);
 if(count>16)return 3;
 for(u32 i=0;i<count;++i){
  u8 *v=response+12+56*i;
  if(U32(v)||seen[v[4]])return 3;
  seen[v[4]]=1;
 }
 u32 matches=0,exact=0,classes=0;
 for(u32 i=0;i<256;++i)if(seen[i]){
  request[0]=0;request[4]=(u8)i;
  if(h!=client(b)||!q(b,h,0x2b,request,8,response,3136))return 3;
  if(!response[0x3e0])return 3;
  if(response[0x54]&&ims(response+0x55)){++matches;if(good(response))++exact;}
  if(response[0x3e1]==1)++classes;
 }
 if(matches||classes)return matches==1&&exact==1&&classes==1?2:3;
 // Force the regular 3GPP QDP builder, not a raw WDS encoder.
 if(!primary(b,h)||new_builder(params,&index,&pdn,1,2)!=1)return 3;
 if(index>255||seen[index]||h!=client(b))return 3;
 request[0]=0;request[4]=(u8)index;
 return q(b,h,0x2b,request,8,response,3136)&&good(response)&&response[0x2a0]&&response[0x2a1]==1?2:3;
}
int typed(uptr b,void*h,u8*req,u8*resp){
 if(U32(req)||!req[0x50]||!ims(req+0x51)||!req[0x38]||U32(req+0x3c)!=3||
    !req[0x7fc]||req[0x7fd]!=1||!live(b)||!primary(b,h)||!claim()||h!=client(b))return 0;
 req[0x3dc]=1;req[0x3dd]=1; /* Class 1, TLV 0x31 */
 req[0x29c]=1;req[0x29d]=1; /* P-CSCF via PCO, TLV 0x1f */
 req[0x412]=0;req[0x418]=0;req[0xc18]=0; /* R5: 0x41/0x42/0xdd */
 return q(b,h,0x27,req,3120,resp,24)&&!U32(resp+8);
}
