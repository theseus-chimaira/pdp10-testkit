/* codegen-forbid: ROT */
/* codegen-require: DPB IDPB */
/* Both the speed and size forms can deposit a uniform bitstream with
   no rotation, while keeping the native path for an unknown selector. */
typedef unsigned int u16 __attribute__((size(16)));
void probe(volatile u16 *p)
{
    *p=0177777;
}
