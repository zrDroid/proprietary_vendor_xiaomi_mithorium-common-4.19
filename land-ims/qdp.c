/* land: repair on native WDS bind; CREATE only via the paired RIL IMS gate. */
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
/* 1: V053; 0: Android has not published the version; -1: other modem. */
static int firmware(uptr b) {
 u8 v[96]={0};
 Prop prop=(Prop)(b+0x25bb0);
 int n=prop("gsm.version.baseband",(char*)v,"");
 if(n<=0)return 0;
 if(n>=(int)sizeof(v))return -1;
 const char tail[]="-V053";
 for(int i=0;i+5<=n;++i){
  if(v[i]==tail[0]&&v[i+1]==tail[1]&&v[i+2]==tail[2]&&v[i+3]==tail[3]&&v[i+4]==tail[4]
    &&(!v[i+5]||v[i+5]==','))return 1;
 }
 return -1;
}
static void *client(uptr b){return **(void***)(b+0x2a5c8);}
/* Private tail of the original RW segment, zeroed by the ELF loader. */
struct session { u32 lock, sub; void *handle; };
static struct session *session(uptr b){return (void*)(b+0x2c090);}
static int try_lock(struct session *s){
 u32 old=0;
 return __atomic_compare_exchange_n(&s->lock,&old,1,0,__ATOMIC_ACQUIRE,__ATOMIC_RELAXED);
}
static void lock(struct session *s){
 while(!try_lock(s))sys(98,(uptr)&s->lock,128,1,0); /* FUTEX_WAIT_PRIVATE */
}
static void unlock(struct session *s){
 __atomic_store_n(&s->lock,0,__ATOMIC_RELEASE);
 sys(98,(uptr)&s->lock,129,1,0); /* FUTEX_WAKE_PRIVATE */
}
static void invalidate(struct session *s){__atomic_store_n(&s->sub,0,__ATOMIC_RELEASE);s->handle=0;}
extern int original_bind(u32);
extern int original_init(const char*,u32,u32);
extern void original_deinit(void);
int hooked_init(uptr b,const char*port,u32 stack,u32 mode) {
 struct session *s=session(b);
 lock(s);
 void *before=client(b);
 int rc=original_init(port,stack,mode);
 if(client(b)!=before)invalidate(s);
 unlock(s);
 return rc;
}
void hooked_deinit(uptr b){
 struct session *s=session(b);
 lock(s);
 invalidate(s);
 original_deinit();
 unlock(s);
}

void hooked_signal_deinit(uptr b){
 // A signal may interrupt the lock owner. Preserve the stock signal path
 // without waiting on this lock; invalidate provisioning before teardown.
 __atomic_store_n(&session(b)->sub,0,__ATOMIC_RELEASE);
 original_deinit();
}

static long now_ms(void){
 long tv[2];
 if(sys(113,1,(uptr)tv,0,0))return -1; /* CLOCK_MONOTONIC */
 return tv[0]*1000+tv[1]/1000000;
}
struct tx {uptr b;void*h;u32 sub;long end;};
static int start(struct tx *t,uptr b,const struct session*s,long budget){
 *t=(struct tx){b,s->handle,__atomic_load_n(&s->sub,__ATOMIC_ACQUIRE),0};
 if(!t->h||t->h!=client(b)||(t->sub!=1&&t->sub!=2))return 0;
 long now=now_ms();
 if(now<0)return 0;
 t->end=now+budget;
 return 1;
}
enum { NOT_SENT=-100000 };
static int send(const struct tx*t,u32 msg,u8 *req,u32 reqn,u8 *r,u32 rn) {
 long now=now_ms();
 if(now<0||now>=t->end||t->h!=client(t->b)||
    t->sub!=__atomic_load_n(&session(t->b)->sub,__ATOMIC_ACQUIRE))return NOT_SENT;
 for(u32 i=0;i<rn;++i)r[i]=0;
 return ((Send)(t->b+0x25c50))(t->h,msg,req,reqn,r,rn,(u32)(t->end-now));
}
static int q(const struct tx*t,u32 msg,u8 *req,u32 reqn,u8 *r,u32 rn) {
 return !send(t,msg,req,reqn,r,rn)&&!U32(r)&&!U32(r+4);
}
static int confirmed(const struct tx*t) {
 _Alignas(8) u8 r[16];
 return q(t,0xb0,0,0,r,sizeof(r))&&r[8]&&U32(r+12)==t->sub;
}
static int good(u8*r) {
 return r[0x54]&&ims(r+0x55)&&r[0x3e0]&&r[0x3e1]==1&&r[0x3c]&&U32(r+0x40)==3
  &&r[0x3d8]&&!r[0x3d9];
}
enum { CONFLICT=-1, ABSENT, READY, NEEDS_PCO };
static int pco(u8 *r) {
 if(!good(r))return CONFLICT;
 if(!r[0x2a0]||r[0x2a1]==0)return NEEDS_PCO; /* 3GPP IDL default: off */
 return r[0x2a1]==1?READY:CONFLICT;
}
static int settings(const struct tx*t,u8 index,u8 *response) {
 _Alignas(8) u8 request[8]={0,0,0,0,index}; /* 3GPP + modem index */
 return q(t,0x2b,request,sizeof(request),response,3136);
}
static int inventory(const struct tx*t,u8 *seen,u8 *index) {
 _Alignas(8) u8 response[14300];
 _Alignas(8) u8 request[184]={1}; /* 3GPP type valid */
 for(u32 i=0;i<256;++i)seen[i]=0;
 if(!q(t,0x2a,request,sizeof(request),response,sizeof(response)))return CONFLICT;
 u32 count=U32(response+8);
 if(count>16)return CONFLICT;
 for(u32 i=0;i<count;++i){
  u8 *v=response+12+56*i;
  if(U32(v)||seen[v[4]])return CONFLICT;
  seen[v[4]]=1;
 }
 u32 matches=0,classes=0;
 int state=CONFLICT;
 for(u32 i=0;i<256;++i)if(seen[i]){
  if(!settings(t,(u8)i,response)||!response[0x3e0])return CONFLICT;
  if(response[0x54]&&ims(response+0x55)){++matches;*index=(u8)i;state=pco(response);}
  if(response[0x3e1]==1)++classes;
 }
 if(!matches&&!classes)return ABSENT;
 return matches==1&&classes==1?state:CONFLICT;
}
static int repair_pco(const struct tx*t,u8 index) {
 _Alignas(8) u8 response[3136];
 // Same client, same identifier and exact profile again before any write.
 if(!settings(t,index,response))return 0;
 int state=pco(response);
 if(state!=NEEDS_PCO)return state==READY;
 _Alignas(8) u8 req[3120]; /* pinned typed MODIFY request (0x0028) */
 _Alignas(8) u8 result[16];
 for(u32 i=0;i<sizeof(req);++i)((volatile u8*)req)[i]=0;
 req[4]=index;                /* TLV 0x01: type=3GPP, actual existing index */
 req[0x2a0]=1;req[0x2a1]=1;   /* TLV 0x1f only; no other optional TLVs */
 // Same idempotent flag: don't resend on a lost response. Read true state once.
 if(send(t,0x28,req,sizeof(req),result,sizeof(result))==NOT_SENT)return 0;
 return settings(t,index,response)&&pco(response)==READY;
}
int hooked_bind(uptr b,u32 sub){
 struct session*s=session(b);
 lock(s);
 invalidate(s);
 int rc=original_bind(sub);
 if(rc==1&&(sub==1||sub==2)){
  __atomic_store_n(&s->sub,sub,__ATOMIC_RELEASE);
  s->handle=client(b);
  struct tx t;
  u8 seen[256], index=0;
  // Early repair is best-effort, existing-profile-only, and never gates RF.
  // Android may not yet publish the baseband property. A typed MODIFY of the
  // standard 3GPP PCO field needs no V053 CREATE quirks in that case.
  // The successful native BIND already confirms this client/subscription.
  if(firmware(b)>=0&&start(&t,b,s,200)&&
     inventory(&t,seen,&index)==NEEDS_PCO)
   (void)repair_pco(&t,index);
 }
 unlock(s);
 return rc;
}
#define PENDING "land-v053-ims-create.claim"
static void clear_pending(long dir) {
 // Only the owner of the CREATE reservation removes it.
 if(!sys(35,dir,(long)PENDING,0,0))sys(82,dir,0,0,0); // unlinkat, fsync
}
static long claim(void) {
 const long flags=524288|32768; // O_CLOEXEC | O_NOFOLLOW
 long dir=sys(56,-100,(long)DIR,16384|flags,0);
 if(dir<0)return -1;
 long fd=sys(56,dir,(long)PENDING,1|64|128|flags,0600);
 if(fd>=0){
  int durable=!sys(82,fd,0,0,0)&&!sys(82,dir,0,0,0);
  sys(57,fd,0,0,0);
  if(durable)return dir;
  clear_pending(dir); // No CREATE was sent.
 }
 sys(57,dir,0,0,0);
 return -1;
}
static int provision(uptr b,void *params,int version){
 struct session*s=session(b);
 struct tx t;
 u8 seen[256], index=0;
 if(!start(&t,b,s,2000)||!confirmed(&t))return 3;
 switch(inventory(&t,seen,&index)){
  case READY:return 2;
  case NEEDS_PCO:return repair_pco(&t,index)?2:3;
  case ABSENT:break;
  default:return 3;
 }
 if(version!=1)return 3; /* V053-specific CREATE really requires V053. */
 u32 created=~0U,pdn=~0U;
 return new_builder(params,&created,&pdn,1,2)==1?2:3;
}
int scoped(uptr b,void *params,const u8 **p,u32 selector,u32 cls){
 if(selector!=0x4c41)return 0;
 if(cls!=1||!p||!p[2]||!ims(p[2])||!p[6]||!p[7]||!same(p[6],"IPV4V6")||
    !same(p[7],"IPV4V6"))return 3;
 int version=firmware(b);
 if(version<0)return 3;
 struct session*s=session(b);
 // Don't put the Android IMS handler behind a native bind or teardown.
 if(!try_lock(s))return 3;
 int rc=provision(b,params,version);
 unlock(s);
 return rc;
}
int typed(uptr b,void*h,u8*req,u8*resp){
 if(U32(req)||!req[0x50]||!ims(req+0x51)||!req[0x38]||U32(req+0x3c)!=3||
    !req[0x7fc]||req[0x7fd]!=1)return 0;
 struct tx t;
 if(!start(&t,b,session(b),2000)||h!=t.h)return 0;
 long dir=claim();
 if(dir<0)return 0;
 u8 seen[256], index=0;
 int ok=0, retain=0;
 // Serialize the actual send, not an earlier snapshot. A concurrent caller
 // may have completed CREATE between our first inventory and reservation.
 // The private builder inherits the confirmed handle under the same lock.
 if(inventory(&t,seen,&index)!=ABSENT)goto out;
 req[0x3dc]=1;req[0x3dd]=1; /* Class 1, TLV 0x31 */
 req[0x29c]=1;req[0x29d]=1; /* P-CSCF via PCO, TLV 0x1f */
 req[0x412]=0;req[0x418]=0;req[0xc18]=0; /* R5: 0x41/0x42/0xdd */
 int rc=send(&t,0x27,req,3120,resp,24);
 if(rc==NOT_SENT)goto out;
 retain=1; /* Crash, transport error or incomplete readback: don't duplicate a possible CREATE. */
 if(rc)goto out;
 if(U32(resp)==1&&U32(resp+4)){
  // Completed rejection + complete fresh inventory: no IMS profile was left.
  if(inventory(&t,seen,&index)==ABSENT)retain=0;
  goto out;
 }
 if(U32(resp)||U32(resp+4)||U32(resp+8)||seen[resp[0xc]])goto out;
 _Alignas(8) u8 response[3136];
 if(settings(&t,resp[0xc],response)&&pco(response)==READY){
  ok=1;
  retain=0;
 }
out:
 if(!retain)clear_pending(dir);
 sys(57,dir,0,0,0);
 return ok;
}
