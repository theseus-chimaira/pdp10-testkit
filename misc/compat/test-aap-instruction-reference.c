/* Direct APR timing probe, including execution in Type 162 fast memory.
 * The batch loader intentionally rejects low-address execution. This
 * test uses the real processor instead of weakening the loader guard.
 * Complete IT0-to-IT0 intervals are logical timing estimates, not
 * independently verified physical times. */
#include "apr.c"
#include <stdarg.h>
#include <unistd.h>

FILE *debugfp;
int dotrace;
Channel *rtcchan;
static Apr *current;
static unsigned int fetches;
static uint64_t first, second;
static unsigned int next_pc;
static uint64_t uuo_vector_read;
static unsigned int uuo_count;
static unsigned int fault_count, pi_count;
static uint64_t request_tick, fault_tick, pi_tick;
static int observe_fault, observe_pi;
static FILE *fault_no_pi_reference, *fault_stop_pi_reference;
static unsigned int pi_target, pi_channel;
static FILE *pi_reference;
static unsigned int pi_sequence[8];
static unsigned int pi_hold_at_accept[8];
static unsigned int pi_entries;
static unsigned int pi_expected_entries;
static uint64_t pi_entry_ticks[8];
static FILE *pi_sequence_reference;
static FILE *pi_user_reference;
static FILE *pi_device_reference, *pi_transfer_reference, *pi_block_reference;
static FILE *io_reference, *io_trap_reference, *io_user_reference, *io_attached_trap_reference;
static FILE *permission_reference, *device_contention_reference;
static unsigned int block_vectors[2], block_vector_count;
static Task transfer_task;
static unsigned int transfer_pc;
static uint64_t transfer_tick;
static int transfer_serviced;
static unsigned int binary_entry, binary_length, binary_device;
static int binary_resume_fd;
static unsigned int binary_phase;
static const word stream_words[] = {0123456701234ULL, 0765432107654ULL, 0000000000377ULL, 0777777777777ULL, 0400000000000ULL, 0000000000000ULL};
static unsigned int stream_count, stream_done, stream_channel;
static word iot_word(unsigned int dev, unsigned int fn, unsigned int ea)
{
    return ((word)0700 << 27) | ((word)dev << 26) | ((word)fn << 23) | ea;
}
static FILE *fault_reference, *deep_fault_reference, *handler_fault_reference;
static FILE *handler_uuo_reference;
static unsigned int handler_uuo_resume, handler_uuo_checkpoints;
/* Optional sample export from the existing checked execution path.
 * The default test output and all semantic/timing oracles stay intact. */
static FILE *reference;
static FILE *trap_reference;
static unsigned int sample;

void trace(char *fmt, ...)
{
    va_list ap;
    const char *name;
    if (!current || strcmp(fmt, "pulse %s\n"))
        return;
    va_start(ap, fmt);
    name = va_arg(ap, const char *);
    va_end(ap);
    if (observe_fault) {
        if (!strcmp(name, "mc_rq_pulse") && !fault_count)
            request_tick = current->pulse_clock;
        if (!strcmp(name, "mc_illeg_address") || !strcmp(name, "mc_non_exist_mem")) {
            ++fault_count;
            fault_tick = current->pulse_clock;
        }
    }
    if ((observe_fault || observe_pi) && !strcmp(name, "iat0")) {
        ++pi_count;
        pi_tick = current->pulse_clock;
        pi_channel = current->pi_req;
        if (observe_pi >= 3) {
            assert(pi_entries < 8);
            pi_sequence[pi_entries] = pi_channel;
            pi_hold_at_accept[pi_entries] = current->pih;
            pi_entry_ticks[pi_entries++] = current->pulse_clock;
        }
    }
    if ((observe_pi == 8 || observe_pi == 14) && !strcmp(name, "it1") && current->pi_cyc) {
        assert(block_vector_count < 2);
        block_vectors[block_vector_count++] = current->pi_ov;
    }
    if (!strcmp(name, "uuo_t2")) {
        uuo_vector_read = current->pulse_clock;
        ++uuo_count;
    }
    if (strcmp(name, "it0"))
        return;
    /* Deliver one actual device service callback at a specified CPU
     * boundary. Host task scheduling and mechanical delay are excluded. */
    if ((observe_pi == 7 || observe_pi == 8) && !transfer_serviced && current->pc == transfer_pc && !current->pi_cyc) {
        assert(transfer_task.f && !(current->iobus.c34 & 0177));
        transfer_task.f(transfer_task.arg);
        assert(current->iobus.c34 & 0177);
        transfer_tick = current->pulse_clock;
        transfer_serviced = 1;
    }
    if (observe_pi == 19 && !current->pi_cyc &&
        (current->pc == 01601 || current->pc == handler_uuo_resume)) {
        /* Ordinary UUO return must not dismiss the active PI level. */
        assert(pi_entries == 1 && current->pih == pi_sequence[0]);
        assert(!current->pir && uuo_count == 1 && !current->ex_user);
        ++handler_uuo_checkpoints;
    }
    if (observe_pi == 11 && current->pih && !current->pi_cyc) {
        /* At the first handler entry the lower competing request
         * remains latched, while the accepted level is held. */
        unsigned int ch;
        for (ch=1; ch<=7 && pi_channel != (0200>>ch); ++ch) {}
        if (pi_entries == 1 && current->pc == 01401 + 010*ch) {
            unsigned int held = current->pih;
            unsigned int pending = current->iobus.c34 & 0177 & ~held;
            assert(current->pir == pending);
        }
    }
    if (observe_pi == 16 && !current->pi_cyc) {
        Ptr *ptr=transfer_task.arg;
        unsigned int i;
        if(current->pc==binary_entry+1) {
            for(i=0;i<binary_length+3;++i) transfer_task.f(ptr);
            assert(ptr->busy && !ptr->flag && ptr->sr==((1U<<binary_length)-1));
            assert(!current->iobus.dev[PTR].req);
        } else if(current->pc==binary_entry+4) {
            assert(!ptr->busy && !ptr->flag && !ptr->pia && !ptr->b);
            ptr->fd=binary_resume_fd;
        } else if(current->pc==binary_entry+5) {
            assert(ptr->busy && !ptr->sr && !ptr->ptr);
            for(i=0;i<8;++i) transfer_task.f(ptr);
            assert(ptr->flag && !ptr->busy && ptr->ptr==0765432107654ULL);
        }
    }
    if (observe_pi == 15 && !current->pi_cyc && stream_done < stream_count) {
        unsigned int i;
        if (binary_device == PTR) {
            Ptr *ptr = transfer_task.arg;
            if (ptr->busy) {
                for (i=0; i<8; ++i) transfer_task.f(ptr);
                assert(ptr->flag && !ptr->busy && ptr->ptr == stream_words[stream_done]);
                ++stream_done;
            }
        } else {
            Ptp *ptp = transfer_task.arg;
            if (ptp->busy) {
                assert(ptp->ptp == (stream_words[stream_done] & 0377));
                transfer_task.f(ptp);
                assert(ptp->flag && !ptp->busy);
                ++stream_done;
            }
        }
    }
    if (observe_pi == 14 && !current->pi_cyc) {
        Ptr *ptr = transfer_task.arg;
        unsigned int i;
        if (current->pc == binary_entry+1 && binary_phase == 0) {
            for (i=0; i<binary_length+3; ++i) transfer_task.f(ptr);
            assert(ptr->busy && !ptr->flag && !current->iobus.dev[PTR].req);
            assert(ptr->sr == ((1U << binary_length)-1));
            binary_phase = 1;
        } else if (current->pc == binary_entry+2 && binary_phase == 1) {
            assert(*getmemref(&current->membus, 01602, 1, NULL) == (0460 | ptr->pia));
            /* Exchange exhausted input for its continuation without a
             * CPU control operation or a reader reset. */
            ptr->fd = binary_resume_fd;
            for (i=0; i<8-binary_length; ++i) transfer_task.f(ptr);
            assert(!ptr->busy && ptr->flag && ptr->ptr == 0123456701234ULL);
            assert(current->iobus.dev[PTR].req == (0200 >> ptr->pia));
            binary_phase = 2;
        }
    }
    if (observe_pi == 13) {
        unsigned int n = 0, i;
        if (binary_device == PTR) {
            Ptr *ptr = transfer_task.arg;
            if (current->pc == binary_entry+1) n = 8;
            if (current->pc == binary_entry+3) n = 3+binary_length;
            if (current->pc == binary_entry+5) n = 1;
            for (i = 0; i < n; ++i) transfer_task.f(transfer_task.arg);
            if (current->pc == binary_entry+1 || current->pc == binary_entry+3) {
                int ready = current->pc == binary_entry+1 || binary_length == 6;
                assert(ptr->flag == ready && ptr->busy == !ready);
                assert(current->iobus.dev[PTR].req == (ready ? 0100 : 0));
            }
        } else if (current->pc == binary_entry+2 || current->pc == binary_entry+4) {
            Ptp *ptp = transfer_task.arg;
            assert(ptp->busy && !ptp->flag);
            transfer_task.f(transfer_task.arg);
            assert(!ptp->busy && ptp->flag && current->iobus.dev[PTP].req == 0100);
        }
    }
    if (++fetches == 1)
        first = current->pulse_clock;
    else if (observe_pi ? (current->pc == pi_target && !current->pi_cyc && (observe_pi < 3 || (pi_entries == pi_expected_entries && !current->pih))) : observe_fault == 1 ? (pi_count && current->pc == 01201 && !current->pi_cyc) : fetches == 2) {
        second = current->pulse_clock;
        next_pc = current->pc;
    }
}
void debug(char *fmt, ...) { (void)fmt; }
void err(char *fmt, ...) { (void)fmt; abort(); }
void addtask(Task t) { transfer_task = t; }

static word instruction(unsigned int op, unsigned int ac, unsigned int addr)
{
    return (word)op << 27 | (word)ac << 23 | addr;
}

enum memory_mode {
    ALL_FAST, CORE_CODE_DATA, CORE_CODE, ALL_CORE
};

static const char *const memory_names[] = {
    "fast162", "core161c", "core-code-fast-data", "all-core161c"
};

/* An explicit instruction address and optional memory-result oracle for
 * control transfers and memory-destination instructions. All fixtures
 * observe AC1/AC2, even for an instruction with an unused AC field. */
struct probe_context {
    unsigned int ac, ea, next_pc;
    int check_memory;
    word memory_result;
    int uuo;
    unsigned int uuo_entry_ticks;
    unsigned int user, relocation;
    unsigned int address_form;
    unsigned int fault, protection;
    unsigned int fault_request_ticks, fault_pi_ticks;
    unsigned int fault_stage, fault_no_pi, memory_disable, fault_depth;
    unsigned int pi_test, pi_enabled, pi_held, pi_post, pi_winner;
    unsigned int pi_accept_ticks;
    unsigned int block_overflow;
    unsigned int io_fn, io_variant, io_trap, io_allowed;
    unsigned int permission_initial, permission_final;
};

/* All UUO address variants resolve to 01234. Index AC4 contains 1;
 * pointer addresses 5 and 0500 distinguish low and core storage.
 * For user relocation, core pointer fetches use the relocated cell. */
static const char *const uuo_address_names[] = {
    "direct", "indexed", "indirect-low", "indirect-core",
    "indexed-indirect-low", "indexed-indirect-core"
};

static uint64_t probe_contextual(const char *name, unsigned int op, word a, word b,
                  unsigned int immediate, word expected, word low, int pair,
                  enum memory_mode mode, unsigned int ticks, word initial_low,
                  const struct probe_context *context)
{
    Apr *apr;
    Mem *core, *fast;
    Device *pi_device = NULL, *second_device = NULL;
    int tape_pipe[2] = {-1, -1}, resume_pipe[2] = {-1, -1};
    unsigned int entry = context && context->fault_stage == 1 ? context->ea :
        mode == ALL_FAST ? 010 : 01000;
    unsigned int operand = mode == CORE_CODE_DATA || mode == ALL_CORE ? 01010 : 3;
    unsigned int i;
    unsigned int ea = context ? context->ea : immediate ? (unsigned int)b : operand;
    unsigned int want_pc = context ? context->next_pc : entry + 1;
    unsigned int user = context ? context->user : 0;
    unsigned int relocation = context ? context->relocation : 0;
    unsigned int physical_entry = entry + (user && entry >= 020 ? relocation << 10 : 0);
    word encoded = instruction(op, context ? context->ac : 1, ea);
    unsigned int form = context ? context->address_form : 0;
    unsigned int indexed = form == 1 || form >= 4;
    unsigned int io_address = context && context->pi_test == 9;
    unsigned int index_ac = io_address ? 6 : 4;
    unsigned int pointer = form >= 2 ? (form & 1 ? 0500 : 5) : 0;
    unsigned int physical_pointer = pointer +
        (user && pointer >= 020 ? relocation << 10 : 0);
    unsigned int physical_ea = ea + (user && ea >= 020 ? relocation << 10 : 0);
    unsigned int physical_data = ea+1 + (user && ea+1 >= 020 ? relocation << 10 : 0);
    word saved_word = encoded;
    uint64_t elapsed;
    if (context && context->pi_test == 9)
        encoded = iot_word(context->pi_post, context->io_fn, ea);
    if (context && context->pi_test == 6)
        encoded = iot_word(context->pi_post, 4, 010 | context->pi_winner);
    if (context && context->pi_test == 8)
        encoded = iot_word(context->pi_post, 4,
            (context->pi_post == PTR ? 020 : 010) | context->pi_winner);
    if (context && context->pi_test == 7)
        encoded = iot_word(context->pi_post, 4,
            (context->pi_post == PTR ? 020 : 0) | context->pi_winner);
    if (context && context->fault_stage == 2)
        encoded |= (word)1 << 22;
    if (context && context->fault_depth)
        encoded = (encoded & ~(word)RT) | 0500;
    if (form) {
        assert(context && (context->uuo || io_address) && form < 6);
        encoded = (encoded & ~((word)RT)) | ((pointer ? pointer : ea) - indexed);
        if (indexed) encoded |= (word)index_ac << 18;
        if (pointer) encoded |= (word)1 << 22;
    }
    apr = (Apr *)makeapr(0, NULL);
    core = makecoremem("/dev/null", 040000);
    fast = nil;
    core->poweron(core);
    attachmem(core, 0, &apr->membus, 0);
    if (mode != ALL_CORE) {
        fast = makefastmem(0);
        fast->poweron(fast);
        attachmem(fast, 0, &apr->membus, -1);
    }
    rtcchan = chancreate(sizeof(RtcMsg), 20);
    apr_set_power(apr, 1);
    aprcycle(apr);
    for (i = 0; apr->pulse && i < 10000; ++i)
        aprcycle(apr);
    assert(!apr->pulse);
    *getmemref(&apr->membus, 1, 1, NULL) = a;
    *getmemref(&apr->membus, 2, 1, NULL) = initial_low;
    *getmemref(&apr->membus, operand, 1, NULL) = b;
    if (!(context && context->fault_stage == 1)) {
        *getmemref(&apr->membus, physical_entry, 1, NULL) =
            encoded;
        *getmemref(&apr->membus, physical_entry + 1, 1, NULL) =
            instruction(0254, 4, 0);
    }
    if (context && context->uuo) {
        /* A standard Type 166 UUO stores at 040 and executes 041.
         * Include the vector instruction, but not the handler body. */
        *getmemref(&apr->membus, 040, 1, NULL) = FW;
        *getmemref(&apr->membus, 041, 1, NULL) = instruction(0264, 0, 01200);
        *getmemref(&apr->membus, 01200, 1, NULL) = FW;
        if (user && relocation)
            *getmemref(&apr->membus, 040 + (relocation << 10), 1, NULL) = FW;
    }
    if (indexed)
        *getmemref(&apr->membus, index_ac, 1, NULL) = 1;
    if (pointer) {
        *getmemref(&apr->membus, physical_pointer, 1, NULL) = ea;
        if (physical_pointer != pointer)
            *getmemref(&apr->membus, pointer, 1, NULL) = 07654;
    }
    observe_fault = context && context->fault ? (context->fault_no_pi ? 2 : 1) : 0;
    if (observe_fault) {
        /* APR channel 6; the vector instruction enters executive mode. */
        *getmemref(&apr->membus, 054, 1, NULL) = instruction(0264, 0, 01200);
        *getmemref(&apr->membus, 01200, 1, NULL) = FW;
        *getmemref(&apr->membus, 040, 1, NULL) = FW;
        *getmemref(&apr->membus, 02000, 1, NULL) = 07654321;
        *getmemref(&apr->membus, 04000, 1, NULL) = 01234567;
        apr->cpa_pia = 6;
        apr->pi_active = context->fault_no_pi != 1;
        apr->pio = 2;
        apr->sw_mem_disable = context->memory_disable;
        if (context->fault_no_pi >= 2) {
            /* Active PI, optionally a lower request blocked by a hold. */
            apr->pih = context->pi_held;
            set_pir(apr, context->pi_post);
        }
        if(context->fault_no_pi && context->fault_stage==1 && context->fault==2) {
            /* NXM instruction fetch supplies zero (UUO 0), not a
             * completed MOVE. Give its real vector a distinct link. */
            *getmemref(&apr->membus,041,1,NULL)=instruction(0264,0,01300);
            *getmemref(&apr->membus,01300,1,NULL)=FW;
        }
        if (context->fault_depth) {
            unsigned int j, delta=user ? relocation<<10 : 0;
            for(j=0;j<context->fault_depth-1;++j) {
                word ptr=(1ULL<<22)|(j+1==context->fault_depth-1 ? ea : 0501+j);
                *getmemref(&apr->membus,0500+j+delta,1,NULL)=ptr;
                if(delta) *getmemref(&apr->membus,0500+j,1,NULL)=07654;
            }
        }
        fault_count = pi_count = 0;
        request_tick = fault_tick = pi_tick = 0;
    }
    if (io_address || (context && context->io_trap == 2)) {
        unsigned int dev = context->pi_post;
        unsigned char byte = 0253;
        pi_device = dev == PTR ? makeptr(0, NULL) : makeptp(0, NULL);
        pi_device->ioconnect(pi_device, &apr->iobus);
        assert(pipe(tape_pipe) == 0);
        if (dev == PTR) {
            Ptr *ptr = (Ptr *)pi_device;
            ptr->fd = tape_pipe[0];
            ptr_setmotor(ptr, 1);
            ptr->busy = 1;
            ptr->flag = 0;
            assert(write(tape_pipe[1], &byte, 1) == 1);
            close(tape_pipe[1]);
            tape_pipe[1] = -1;
            transfer_task.f(transfer_task.arg);
            assert(ptr->flag && !ptr->busy && ptr->ptr == byte);
        } else {
            Ptp *ptp = (Ptp *)pi_device;
            ptp->fd = tape_pipe[1];
            ptp->flag = 1;
        }
    }
    if (context && context->io_trap == 2) {
        *getmemref(&apr->membus, physical_ea, 1, NULL) = 0777776001234ULL;
        *getmemref(&apr->membus, physical_data, 1, NULL) = 07654321;
        if (physical_ea != ea) *getmemref(&apr->membus, ea, 1, NULL) = 01234567;
    }
    observe_pi = context ? context->pi_test : 0;
    if (observe_pi) {
        /* Actual CONO PI posts requests, rather than calling a PI helper.
         * Each channel has a distinct JSR linkage and handler address. */
        unsigned int ch;
        for (ch = 1; ch <= 7; ++ch) {
            *getmemref(&apr->membus, 040 + 2*ch, 1, NULL) = instruction(0264, 0, 01200 + 2*ch);
            *getmemref(&apr->membus, 01200 + 2*ch, 1, NULL) = FW;
        }
        apr->pi_active = context->pi_enabled;
        apr->pio = 0177;
        apr->pih = context->pi_held;
        pi_target = want_pc;
        pi_count = pi_channel = 0;
        pi_tick = 0;
        pi_entries = 0;
        if (observe_pi == 19) {
            unsigned int channel=context->pi_winner, h=01400+010*channel;
            pi_expected_entries=1;
            handler_uuo_resume=h+2;
            handler_uuo_checkpoints=0;
            *getmemref(&apr->membus,040+2*channel,1,NULL)=instruction(0264,0,h);
            *getmemref(&apr->membus,h,1,NULL)=FW;
            *getmemref(&apr->membus,h+1,1,NULL)=instruction(context->io_variant,1,01234);
            *getmemref(&apr->membus,h+2,1,NULL)=instruction(0254,010,h)|(1ULL<<22);
            *getmemref(&apr->membus,040,1,NULL)=FW;
            *getmemref(&apr->membus,041,1,NULL)=instruction(0264,0,01600);
            *getmemref(&apr->membus,01600,1,NULL)=FW;
            *getmemref(&apr->membus,01601,1,NULL)=instruction(0254,2,01600)|(1ULL<<22);
            *getmemref(&apr->membus,entry+1,1,NULL)=instruction(0255,0,0);
        } else if (observe_pi == 18) {
            unsigned int outer=context->pi_post, inner=context->pi_winner;
            unsigned int h=01400+010*outer, ahandler=01600;
            unsigned int variant=context->io_variant;
            /* On the same level, the first guest handler replaces its
             * vector before raising NXM, so the subsequent entry uses
             * independent linkage. The held level must not nest. */
            observe_fault=3;
            fault_count=0; request_tick=fault_tick=0;
            apr->cpa_pia=inner;
            pi_expected_entries=2;
            *getmemref(&apr->membus,040+2*outer,1,NULL)=instruction(0264,0,h);
            *getmemref(&apr->membus,040+2*inner,1,NULL)=instruction(0264,0,ahandler);
            *getmemref(&apr->membus,h,1,NULL)=FW;
            *getmemref(&apr->membus,h+1,1,NULL)=instruction(variant==2 ? 0350 : 0200,1,040000)|(variant==1 ? (1ULL<<22) : 0);
            *getmemref(&apr->membus,h+2,1,NULL)=instruction(0255,0,0);
            *getmemref(&apr->membus,h+3,1,NULL)=instruction(0254,010,h)|(1ULL<<22);
            *getmemref(&apr->membus,ahandler,1,NULL)=FW;
            *getmemref(&apr->membus,ahandler+1,1,NULL)=iot_word(CPA,4,010000|inner);
            if (outer == inner) {
                unsigned int vector = 040+2*outer;
                *getmemref(&apr->membus,vector,1,NULL)=instruction(0264,0,h);
                *getmemref(&apr->membus,h+1,1,NULL)=instruction(0200,3,h+6);
                *getmemref(&apr->membus,h+2,1,NULL)=instruction(0202,3,vector);
                *getmemref(&apr->membus,h+3,1,NULL)=instruction(variant==2 ? 0350 : 0200,1,040000)|(variant==1 ? (1ULL<<22) : 0);
                *getmemref(&apr->membus,h+4,1,NULL)=instruction(0255,0,0);
                *getmemref(&apr->membus,h+5,1,NULL)=instruction(0254,010,h)|(1ULL<<22);
                *getmemref(&apr->membus,h+6,1,NULL)=instruction(0264,0,ahandler);
            }
            /* An indirect-read fault interrupts before the instruction
             * completes. Skip that faulting instruction after recovery. */
            if(inner<outer && variant==1) {
                *getmemref(&apr->membus,ahandler+2,1,NULL)=instruction(0350,0,ahandler);
                *getmemref(&apr->membus,ahandler+3,1,NULL)=instruction(0254,010,ahandler)|(1ULL<<22);
            } else
                *getmemref(&apr->membus,ahandler+2,1,NULL)=instruction(0254,010,ahandler)|(1ULL<<22);
            /* The indirect NXM path resolves zero; make that read distinct. */
            *getmemref(&apr->membus,0,1,NULL)=07654;
            *getmemref(&apr->membus,entry+1,1,NULL)=instruction(0255,0,0);
            *getmemref(&apr->membus,entry+2,1,NULL)=instruction(0255,0,0);
        } else if (observe_pi == 17) {
            unsigned int ch=context->pi_winner, mask=0200>>ch, h=01400+010*ch;
            unsigned int variant=context->io_variant, dev=context->pi_post;
            /* Pulse a real ready request with PI inactive, withdraw it,
             * optionally mask the channel, then activate PI. */
            apr->pio=variant ? mask : 0;
            pi_expected_entries=!!variant;
            pi_device=dev==PTR ? makeptr(0,NULL) : makeptp(0,NULL);
            pi_device->ioconnect(pi_device,&apr->iobus);
            *getmemref(&apr->membus,entry+1,1,NULL)=iot_word(dev,4,0);
            *getmemref(&apr->membus,entry+2,1,NULL)=variant==2 ? iot_word(PI,4,01000|mask) : instruction(0255,0,0);
            *getmemref(&apr->membus,entry+3,1,NULL)=iot_word(PI,4,0200);
            *getmemref(&apr->membus,entry+4,1,NULL)=instruction(0255,0,0);
            *getmemref(&apr->membus,040+2*ch,1,NULL)=instruction(0264,0,h);
            *getmemref(&apr->membus,h,1,NULL)=FW;
            *getmemref(&apr->membus,h+1,1,NULL)=instruction(0254,010,h)|((word)1<<22);
        } else if (observe_pi == 16) {
            unsigned int k;
            unsigned char gap[2]={0,0177};
            Ptr *ptr;
            binary_entry=entry; binary_length=context->io_variant;
            pi_expected_entries=0; apr->pio=0;
            assert(pipe(tape_pipe)==0 && pipe(resume_pipe)==0);
            binary_resume_fd=resume_pipe[0];
            pi_device=makeptr(0,NULL); pi_device->ioconnect(pi_device,&apr->iobus);
            ptr=(Ptr *)pi_device; ptr->fd=tape_pipe[0]; ptr_setmotor(ptr,1);
            assert(write(tape_pipe[1],gap,2)==2 && write(resume_pipe[1],gap,2)==2);
            for(k=0;k<6;++k) {
                unsigned char c=0200|((0123456701234ULL>>(30-6*k))&077);
                if(k<binary_length) assert(write(tape_pipe[1],&c,1)==1);
                c=0200|((0765432107654ULL>>(30-6*k))&077);
                assert(write(resume_pipe[1],&c,1)==1);
            }
            close(tape_pipe[1]); tape_pipe[1]=-1;
            close(resume_pipe[1]); resume_pipe[1]=-1;
            *getmemref(&apr->membus,entry+1,1,NULL)=iot_word(PTR,5,01600);
            *getmemref(&apr->membus,entry+2,1,NULL)=context->block_overflow ? iot_word(CPA,4,0200000) : iot_word(PTR,4,0);
            *getmemref(&apr->membus,entry+3,1,NULL)=iot_word(PTR,5,01601);
            *getmemref(&apr->membus,entry+4,1,NULL)=iot_word(PTR,4,061);
            *getmemref(&apr->membus,entry+5,1,NULL)=iot_word(PTR,5,01602);
            *getmemref(&apr->membus,entry+6,1,NULL)=iot_word(PTR,1,01603);
            *getmemref(&apr->membus,entry+7,1,NULL)=iot_word(PTR,4,0);
            for(k=01600;k<=01603;++k) *getmemref(&apr->membus,k,1,NULL)=FW;
        } else if (observe_pi == 15) {
            unsigned int ch=context->pi_winner, h=01400+010*ch, j,k;
            binary_device=context->pi_post;
            stream_count=context->io_variant;
            stream_done=0; stream_channel=ch;
            pi_expected_entries=stream_count;
            assert(pipe(tape_pipe)==0);
            pi_device=binary_device==PTR ? makeptr(0,NULL) : makeptp(0,NULL);
            pi_device->ioconnect(pi_device,&apr->iobus);
            if (binary_device==PTR) {
                ((Ptr *)pi_device)->fd=tape_pipe[0];
                ptr_setmotor((Ptr *)pi_device,1);
                for (j=0; j<stream_count; ++j) {
                    unsigned char gap[2]={0,0177};
                    assert(write(tape_pipe[1],gap,2)==2);
                    for (k=0;k<6;++k) {
                        unsigned char c=0200|((stream_words[j]>>(30-6*k))&077);
                        assert(write(tape_pipe[1],&c,1)==1);
                    }
                }
                close(tape_pipe[1]); tape_pipe[1]=-1;
            } else ((Ptp *)pi_device)->fd=tape_pipe[1];
            *getmemref(&apr->membus,040+2*ch,1,NULL)=iot_word(binary_device,binary_device==PTR ? 0 : 2,01600);
            *getmemref(&apr->membus,041+2*ch,1,NULL)=instruction(0264,0,h);
            *getmemref(&apr->membus,h,1,NULL)=FW;
            *getmemref(&apr->membus,h+1,1,NULL)=iot_word(PI,4,01000|(0200>>ch));
            *getmemref(&apr->membus,h+2,1,NULL)=instruction(0476,0,01700); /* SETOM */
            *getmemref(&apr->membus,h+3,1,NULL)=instruction(0254,010,h)|((word)1<<22);
            *getmemref(&apr->membus,01600,1,NULL)=((word)(01000000-stream_count)<<18)|01600;
            for(j=0;j<stream_count;++j) *getmemref(&apr->membus,01601+j,1,NULL)=binary_device==PTR ? FW : stream_words[j];
            *getmemref(&apr->membus,01601+stream_count,1,NULL)=01234567;
            *getmemref(&apr->membus,01700,1,NULL)=0;
            *getmemref(&apr->membus,entry+1,1,NULL)=instruction(0336,0,01700); /* SKIPN */
            *getmemref(&apr->membus,entry+2,1,NULL)=instruction(0254,0,entry+1);
            *getmemref(&apr->membus,entry+3,1,NULL)=binary_device==PTR ? instruction(0255,0,0) : iot_word(PTP,7,010);
            *getmemref(&apr->membus,entry+4,1,NULL)=binary_device==PTR ? instruction(0255,0,0) : instruction(0254,0,entry+3);
            *getmemref(&apr->membus,entry+5,1,NULL)=iot_word(binary_device,4,0);
        } else if (observe_pi == 14) {
            unsigned int ch = context->pi_winner, h = 01400+010*ch, k;
            const word value = 0123456701234ULL;
            unsigned char gap[2] = {0, 0177};
            Ptr *ptr;
            binary_entry = entry;
            binary_length = context->io_variant;
            binary_phase = 0;
            pi_expected_entries = 1;
            block_vector_count = 0;
            assert(pipe(tape_pipe) == 0 && pipe(resume_pipe) == 0);
            binary_resume_fd = resume_pipe[0];
            pi_device = makeptr(0, NULL);
            pi_device->ioconnect(pi_device, &apr->iobus);
            ptr = (Ptr *)pi_device;
            ptr->fd = tape_pipe[0]; ptr_setmotor(ptr, 1);
            assert(write(tape_pipe[1], gap, 2) == 2);
            assert(write(resume_pipe[1], gap, 2) == 2);
            for (k=0; k<6; ++k) {
                unsigned char c = 0200 | ((value >> (30-6*k)) & 077);
                assert(write(k<binary_length ? tape_pipe[1] : resume_pipe[1], &c, 1) == 1);
            }
            close(tape_pipe[1]); tape_pipe[1] = -1;
            close(resume_pipe[1]); resume_pipe[1] = -1;
            *getmemref(&apr->membus, 040+2*ch, 1, NULL) = iot_word(PTR, 0, 01600);
            *getmemref(&apr->membus, 041+2*ch, 1, NULL) = instruction(0264, 0, h);
            *getmemref(&apr->membus, h, 1, NULL) = FW;
            *getmemref(&apr->membus, h+1, 1, NULL) = instruction(0254, 010, h) | ((word)1<<22);
            *getmemref(&apr->membus, 01600, 1, NULL) = ((word)(context->block_overflow ? 0777777 : 0777776)<<18)|01600;
            *getmemref(&apr->membus, 01601, 1, NULL) = FW;
            *getmemref(&apr->membus, 01602, 1, NULL) = FW;
            *getmemref(&apr->membus, entry+1, 1, NULL) = iot_word(PTR, 5, 01602);
            *getmemref(&apr->membus, entry+2, 1, NULL) = instruction(0255, 0, 0);
            *getmemref(&apr->membus, entry+3, 1, NULL) = iot_word(PTR, 4, 0);
        } else if (observe_pi == 13) {
            unsigned int j, k;
            const word values[2] = {0123456701234ULL, 0765432107654ULL};
            binary_entry = entry;
            binary_length = context->io_variant;
            binary_device = context->pi_post;
            pi_expected_entries = 0;
            /* Observe device requests without latching them in PIR. */
            apr->pio = 0;
            assert(pipe(tape_pipe) == 0);
            if (binary_device == PTR) {
                Ptr *ptr;
                pi_device = makeptr(0, NULL);
                pi_device->ioconnect(pi_device, &apr->iobus);
                ptr = (Ptr *)pi_device;
                ptr->fd = tape_pipe[0]; ptr_setmotor(ptr, 1);
                for (j = 0; j < 2; ++j) {
                    unsigned char gap[2] = {0, 0177};
                    assert(write(tape_pipe[1], gap, 2) == 2);
                    for (k = 0; k < (j ? binary_length : 6); ++k) {
                        unsigned char c = 0200 | ((values[j] >> (30-6*k)) & 077);
                        assert(write(tape_pipe[1], &c, 1) == 1);
                    }
                }
                close(tape_pipe[1]); tape_pipe[1] = -1;
                *getmemref(&apr->membus, entry+1, 1, NULL) = iot_word(PTR, 5, 01600);
                *getmemref(&apr->membus, entry+2, 1, NULL) = iot_word(PTR, 1, 01601);
                *getmemref(&apr->membus, entry+3, 1, NULL) = iot_word(PTR, 5, 01602);
                *getmemref(&apr->membus, entry+4, 1, NULL) = binary_length == 6 ? iot_word(PTR, 1, 01603) : instruction(0255, 0, 0);
                *getmemref(&apr->membus, entry+5, 1, NULL) = iot_word(PTR, 5, 01604);
                for (j=01600; j<=01604; ++j) *getmemref(&apr->membus, j, 1, NULL) = FW;
            } else {
                pi_device = makeptp(0, NULL);
                pi_device->ioconnect(pi_device, &apr->iobus);
                ((Ptp *)pi_device)->fd = tape_pipe[1];
                *getmemref(&apr->membus, 01600, 1, NULL) = 0377;
                *getmemref(&apr->membus, 01601, 1, NULL) = 0100;
                *getmemref(&apr->membus, entry+1, 1, NULL) = iot_word(PTP, 3, 01600);
                *getmemref(&apr->membus, entry+2, 1, NULL) = iot_word(PTP, 5, 01602);
                *getmemref(&apr->membus, entry+3, 1, NULL) = iot_word(PTP, 3, 01601);
                *getmemref(&apr->membus, entry+4, 1, NULL) = iot_word(PTP, 5, 01603);
            }
        } else if (observe_pi == 11) {
            unsigned int p = context->pi_winner, r = context->pi_post;
            unsigned int ch;
            pi_expected_entries = p == r ? 1 : 2;
            pi_device = makeptp(0, NULL);
            second_device = makeptr(0, NULL);
            pi_device->ioconnect(pi_device, &apr->iobus);
            second_device->ioconnect(second_device, &apr->iobus);
            /* Both real device requests are posted while PI is off.
             * Enable PI only after both requests are on the bus. */
            *getmemref(&apr->membus, entry+1, 1, NULL) = iot_word(PTR, 4, 010|r);
            *getmemref(&apr->membus, entry+2, 1, NULL) = iot_word(PI, 4, 0200);
            *getmemref(&apr->membus, entry+3, 1, NULL) = instruction(0255, 0, 0);
            for (ch = 1; ch <= 7; ++ch) {
                unsigned int h = 01400+010*ch, n = h+1;
                *getmemref(&apr->membus, 040+2*ch, 1, NULL) = instruction(0264, 0, h);
                *getmemref(&apr->membus, h, 1, NULL) = FW;
                if (ch == p) *getmemref(&apr->membus, n++, 1, NULL) = iot_word(PTP, 4, 0);
                if (ch == r) *getmemref(&apr->membus, n++, 1, NULL) = iot_word(PTR, 4, 0);
                *getmemref(&apr->membus, n, 1, NULL) = instruction(0254, 010, h) | ((word)1 << 22);
            }
        } else if (observe_pi == 10) {
            pi_expected_entries = 0;
            /* CONO APR and CONI APR use the real bus callback. */
            *getmemref(&apr->membus, entry+1, 1, NULL) = iot_word(CPA, 5, 01600);
            *getmemref(&apr->membus, 01600, 1, NULL) = FW;
        } else if (observe_pi == 9) {
            unsigned int dev = context->pi_post, fn = context->io_fn;
            unsigned char byte = 0253;
            pi_expected_entries = 0;
            if (fn == 0 || fn == 2) {
                *getmemref(&apr->membus, physical_ea, 1, NULL) = ((word)(context->io_variant ? 0777777 : 0777776) << 18) | ea;
                *getmemref(&apr->membus, physical_data, 1, NULL) = dev == PTP ? byte : FW;
            } else if (fn == 1 || fn == 5)
                *getmemref(&apr->membus, physical_ea, 1, NULL) = FW;
            else if (fn == 3)
                *getmemref(&apr->membus, physical_ea, 1, NULL) = byte;
            if (user && relocation && physical_ea != ea && fn < 6 && fn != 4) {
                *getmemref(&apr->membus, ea, 1, NULL) = 07654321;
                if (fn == 0 || fn == 2) *getmemref(&apr->membus, ea+1, 1, NULL) = 01234567;
            }
        } else if (observe_pi == 8) {
            unsigned int dev = context->pi_post, ch = context->pi_winner;
            unsigned int vector = 040+2*ch, h = 01400+010*ch;
            unsigned char byte = 0253;
            pi_expected_entries = 1;
            block_vector_count = 0;
            transfer_serviced = dev == PTP;
            transfer_pc = entry+1;
            pi_device = dev == PTP ? makeptp(0, NULL) : makeptr(0, NULL);
            pi_device->ioconnect(pi_device, &apr->iobus);
            *getmemref(&apr->membus, vector, 1, NULL) = iot_word(dev, dev == PTP ? 2 : 0, 01600);
            *getmemref(&apr->membus, vector+1, 1, NULL) = instruction(0264, 0, h);
            *getmemref(&apr->membus, h, 1, NULL) = FW;
            *getmemref(&apr->membus, h+1, 1, NULL) = instruction(0254, 010, h) | ((word)1 << 22);
            *getmemref(&apr->membus, 01600, 1, NULL) = ((word)(context->block_overflow ? 0777777 : 0777776) << 18) | 01600;
            *getmemref(&apr->membus, 01601, 1, NULL) = dev == PTP ? byte : FW;
            *getmemref(&apr->membus, entry+1, 1, NULL) = dev == PTP ?
                instruction(0255, 0, 0) : iot_word(dev, 4, 0);
            assert(pipe(tape_pipe) == 0);
            if (dev == PTP) {
                ((Ptp *)pi_device)->fd = tape_pipe[1];
            } else {
                ((Ptr *)pi_device)->fd = tape_pipe[0];
                ptr_setmotor((Ptr *)pi_device, 1);
                assert(write(tape_pipe[1], &byte, 1) == 1);
                close(tape_pipe[1]);
                tape_pipe[1] = -1;
            }
        } else if (observe_pi == 6 || observe_pi == 7) {
            unsigned int dev = context->pi_post, ch = context->pi_winner;
            unsigned int h = 01400 + 010*ch;
            pi_expected_entries = 1;
            pi_device = dev == PTP ? makeptp(0, NULL) : makeptr(0, NULL);
            pi_device->ioconnect(pi_device, &apr->iobus);
            *getmemref(&apr->membus, 040+2*ch, 1, NULL) = instruction(0264, 0, h);
            *getmemref(&apr->membus, h, 1, NULL) = FW;
            /* Verify the device's ready flag with CONSO; a failed skip
             * stops before acknowledgment and cannot pass this fixture. */
            *getmemref(&apr->membus, h+1, 1, NULL) = iot_word(dev, 7, 010);
            *getmemref(&apr->membus, h+2, 1, NULL) = instruction(0254, 4, 0);
            *getmemref(&apr->membus, h+3, 1, NULL) = iot_word(dev, 4, 0);
            *getmemref(&apr->membus, h+4, 1, NULL) = instruction(0254, 010, h) | ((word)1 << 22);
            *getmemref(&apr->membus, entry+1, 1, NULL) = instruction(0255, 0, 0);
            if (observe_pi == 7) {
                unsigned char byte = 0253;
                assert(pipe(tape_pipe) == 0);
                assert(transfer_task.arg == pi_device);
                transfer_serviced = 0;
                transfer_tick = 0;
                if (dev == PTP) {
                    ((Ptp *)pi_device)->fd = tape_pipe[1];
                    *getmemref(&apr->membus, 01600, 1, NULL) = byte;
                    *getmemref(&apr->membus, entry+1, 1, NULL) = iot_word(dev, 3, 01600);
                    transfer_pc = entry+2;
                } else {
                    ((Ptr *)pi_device)->fd = tape_pipe[0];
                    ptr_setmotor((Ptr *)pi_device, 1);
                    assert(write(tape_pipe[1], &byte, 1) == 1);
                    close(tape_pipe[1]);
                    tape_pipe[1] = -1;
                    *getmemref(&apr->membus, 01600, 1, NULL) = FW;
                    *getmemref(&apr->membus, h+3, 1, NULL) = iot_word(dev, 1, 01600);
                    *getmemref(&apr->membus, h+4, 1, NULL) = iot_word(dev, 4, 0);
                    *getmemref(&apr->membus, h+5, 1, NULL) = instruction(0254, 010, h) | ((word)1 << 22);
                    transfer_pc = entry+1;
                }
                *getmemref(&apr->membus, transfer_pc, 1, NULL) = instruction(0255, 0, 0);
            }
        } else if (observe_pi == 5) {
            unsigned int h = 01400 + 010*context->pi_winner;
            unsigned int vector = 040 + 2*context->pi_winner;
            pi_expected_entries = 1;
            *getmemref(&apr->membus, vector, 1, NULL) = instruction(0264, 0, h);
            *getmemref(&apr->membus, h, 1, NULL) = FW;
            *getmemref(&apr->membus, h+1, 1, NULL) = instruction(0254, 012, h) | ((word)1 << 22);
            if (relocation) {
                *getmemref(&apr->membus, vector+(relocation<<10), 1, NULL) = FW;
                *getmemref(&apr->membus, h+(relocation<<10), 1, NULL) = FW;
                if (entry >= 020)
                    *getmemref(&apr->membus, entry, 1, NULL) = instruction(0201, 1, 01234);
            }
            /* Pending software request at the initial user instruction boundary. */
            set_pir(apr, 0200 >> context->pi_winner);
        } else if (observe_pi >= 3) {
            /* Start by requesting the lower-priority channel L. Its
             * handler posts H, then returns. H returns to L using JEN
             * with indirection through its actual saved linkage word.
             * H also posts H (held, must be discarded).
             * After L returns, a second independent request for H is
             * serviced, proving its hold was released. */
            unsigned int hi = context->pi_winner, lo = context->pi_post;
            /* Use spaced handlers, since each needs several words. */
            unsigned int h = 01400 + 010*hi, l = 01400 + 010*lo;
            *getmemref(&apr->membus, 040 + 2*hi, 1, NULL) = instruction(0264, 0, h);
            *getmemref(&apr->membus, 040 + 2*lo, 1, NULL) = instruction(0264, 0, l);
            *getmemref(&apr->membus, h, 1, NULL) = FW;
            *getmemref(&apr->membus, l, 1, NULL) = FW;
            if (observe_pi == 3) {
                pi_expected_entries = 3;
                *getmemref(&apr->membus, l+1, 1, NULL) = 0700600004000ULL | (0200 >> hi);
                *getmemref(&apr->membus, l+2, 1, NULL) = instruction(0254, 010, l) | ((word)1 << 22);
                *getmemref(&apr->membus, h+1, 1, NULL) = 0700600004000ULL | (0200 >> hi);
                *getmemref(&apr->membus, h+2, 1, NULL) = instruction(0254, 010, h) | ((word)1 << 22);
                *getmemref(&apr->membus, physical_entry+1, 1, NULL) = 0700600004000ULL | (0200 >> hi);
            } else {
                /* H posts L while H is held. L must wait until JEN
                 * releases H, then return to the original mainline. */
                pi_expected_entries = 2;
                *getmemref(&apr->membus, h+1, 1, NULL) = 0700600004000ULL | (0200 >> lo);
                *getmemref(&apr->membus, h+2, 1, NULL) = instruction(0254, 010, h) | ((word)1 << 22);
                *getmemref(&apr->membus, l+1, 1, NULL) = instruction(0254, 010, l) | ((word)1 << 22);
                *getmemref(&apr->membus, physical_entry+1, 1, NULL) = instruction(0255, 0, 0);
            }
            /* A distinct mainline completion PC also prevents SIMH's
             * breakpoint from stopping before pending PI delivery. */
            *getmemref(&apr->membus, physical_entry+2, 1, NULL) = instruction(0255, 0, 0);
        }
    }
    fetches = 0;
    second = 0;
    uuo_count = 0;
    uuo_vector_read = 0;
    current = apr;
    apr->pc = entry;
    /* Seed the architectural mode and relocation registers at IT0.
     * Page zero (0..01777) is the only permitted user page. */
    apr->ex_user = user;
    if (context && context->io_allowed) apr->cpa_iot_user = 1;
    if (observe_pi == 10) apr->cpa_iot_user = context->permission_initial;
    apr->pr = context ? context->protection : 0;
    apr->rlr = relocation;
    apr->run = 1;
    pulse(apr, &it0, 1);
    for (i = 0; i < 10000 && !second && apr->pulse; ++i)
        aprcycle(apr);
    current = NULL;
    if (observe_pi == 19) {
        unsigned int ch=context->pi_winner, h=01400+010*ch;
        word saved=*getmemref(&apr->membus,040,1,NULL);
        word olink=*getmemref(&apr->membus,h,1,NULL);
        word ulink=*getmemref(&apr->membus,01600,1,NULL);
        assert(second && next_pc==want_pc && pi_count==1 && pi_entries==1);
        assert(pi_sequence[0]==(0200>>ch) && !pi_hold_at_accept[0]);
        assert(!apr->pih && !apr->pir && !apr->pi_req && !apr->pi_cyc);
        assert(apr->pi_active && !apr->ex_user && !apr->ex_ill_op);
        assert(handler_uuo_checkpoints==2 && uuo_count==1);
        assert(saved==instruction(context->io_variant,1,01234));
        /* The first vector JSR sets the PC-change flag, saved by the
         * second JSR just as in the nested APR linkage fixtures. */
        assert(olink==entry+1 && ulink==(F3 | (word)(h+2)));
        assert(*getmemref(&apr->membus,1,1,NULL)==a);
        assert(*getmemref(&apr->membus,2,1,NULL)==initial_low);
        assert(*getmemref(&apr->membus,041,1,NULL)==instruction(0264,0,01600));
        elapsed=second-first;
        assert(elapsed==ticks);
        assert(pi_entry_ticks[0]-first==(mode==ALL_FAST ? 3381 : 5751));
        assert(uuo_vector_read-first==(mode==ALL_FAST ? 18531 : 20901));
        if(handler_uuo_reference)
            fprintf(handler_uuo_reference,"%s\t%u\t%03o\t%06o\t%06o\t%012llo\t%012llo\t%012llo\t%llu\t%llu\t%llu\n",memory_names[mode],ch,context->io_variant,entry,next_pc,(unsigned long long)saved,(unsigned long long)olink,(unsigned long long)ulink,(unsigned long long)(pi_entry_ticks[0]-first),(unsigned long long)(uuo_vector_read-first),(unsigned long long)elapsed);
        observe_pi=0; goto cleanup;
    }
    if (observe_pi == 18) {
        unsigned int outer=context->pi_post, inner=context->pi_winner;
        unsigned int h=01400+010*outer, variant=context->io_variant;
        unsigned int om=0200>>outer, im=0200>>inner;
        word olink=*getmemref(&apr->membus,h,1,NULL);
        word ilink=*getmemref(&apr->membus,01600,1,NULL);
        word result=*getmemref(&apr->membus,1,1,NULL);
        assert(second && next_pc==want_pc && pi_count==2 && pi_entries==2);
        assert(pi_sequence[0]==om && pi_sequence[1]==im);
        assert(!pi_hold_at_accept[0] && pi_hold_at_accept[1]==(inner<outer ? om : 0));
        assert(!apr->pih && !apr->pir && !apr->pi_req && !apr->pi_cyc);
        assert(!apr->cpa_non_exist_mem && !apr->iobus.dev[CPA].req);
        assert(apr->pi_active && !apr->ex_user && !uuo_count);
        assert(olink==entry+1);
        assert(ilink==(F3 | (word)(inner<outer ? h+2 : entry+1)));
        assert(result==(variant==2 ? 1 : variant==1 ? (inner<outer ? a : 07654) : 0));
        assert(*getmemref(&apr->membus,2,1,NULL)==initial_low);
        assert(*getmemref(&apr->membus,0,1,NULL)==07654);
        /* An early indirect fault can interrupt before completing EA. */
        assert(fault_count==1 && fault_tick-request_tick==100000);
        elapsed=second-first;
        if(ticks) {
            assert(elapsed==ticks);
            assert(pi_entry_ticks[0]-first==(mode==ALL_FAST ? 3381 : 5751));
            assert(fault_tick-first==context->fault_request_ticks);
            assert(pi_entry_ticks[1]-first==context->fault_pi_ticks);
        }
        if(handler_fault_reference)
            fprintf(handler_fault_reference,"%s\t%u\t%u\t%u\t%06o\t%06o\t%012llo\t%012llo\t%012llo\t%llu\t%llu\t%llu\t%llu\n",memory_names[mode],outer,inner,variant,entry,next_pc,(unsigned long long)olink,(unsigned long long)ilink,(unsigned long long)result,(unsigned long long)(pi_entry_ticks[0]-first),(unsigned long long)(fault_tick-first),(unsigned long long)(pi_entry_ticks[1]-first),(unsigned long long)elapsed);
        observe_fault=observe_pi=0; goto cleanup;
    }
    if (observe_pi == 17) {
        unsigned int ch=context->pi_winner, mask=0200>>ch, variant=context->io_variant;
        assert(second && next_pc==want_pc && pi_count==!!variant && pi_entries==!!variant);
        if(variant) assert(pi_sequence[0]==mask && !pi_hold_at_accept[0]);
        assert(apr->pi_active && apr->pio==(variant==1 ? mask : 0));
        assert(!apr->pih && !apr->pir && !apr->pi_req && !apr->pi_cyc);
        assert(!apr->iobus.dev[context->pi_post].req && !(apr->iobus.c34&0177));
        assert(*getmemref(&apr->membus,01400+010*ch,1,NULL)==(variant ? entry+4 : FW));
        assert(*getmemref(&apr->membus,1,1,NULL)==a && *getmemref(&apr->membus,2,1,NULL)==initial_low);
        elapsed=second-first; observe_pi=0; goto cleanup;
    }
    if (observe_pi == 16) {
        Ptr *ptr=(Ptr *)pi_device;
        unsigned char c;
        assert(second && next_pc==want_pc && !pi_count && !uuo_count);
        assert(!apr->pi_active && !apr->pih && !apr->pir && !apr->pi_req);
        assert(!ptr->busy && !ptr->flag && !ptr->pia && !ptr->b && !apr->iobus.dev[PTR].req);
        assert(*getmemref(&apr->membus,01600,1,NULL)==0461);
        assert(*getmemref(&apr->membus,01601,1,NULL)==0400);
        assert(*getmemref(&apr->membus,01602,1,NULL)==0451);
        assert(*getmemref(&apr->membus,01603,1,NULL)==0765432107654ULL);
        assert(read(resume_pipe[0],&c,1)==0);
        assert(*getmemref(&apr->membus,1,1,NULL)==a && *getmemref(&apr->membus,2,1,NULL)==initial_low);
        elapsed=second-first; observe_pi=0; goto cleanup;
    }
    if (observe_pi == 15) {
        unsigned int ch=stream_channel, j;
        word link=*getmemref(&apr->membus,01400+010*ch,1,NULL);
        unsigned char c;
        assert(second && next_pc==want_pc && stream_done==stream_count);
        assert(pi_count==stream_count && pi_entries==stream_count);
        for(j=0;j<stream_count;++j) assert(pi_sequence[j]==(0200>>ch) && !pi_hold_at_accept[j]);
        assert(!apr->pih && !apr->pir && !apr->pi_req && !apr->pi_cyc && apr->pi_active);
        assert(apr->pio==(0177&~(0200>>ch)) && !apr->iobus.dev[binary_device].req);
        assert((link&RT)==entry+1 || (link&RT)==entry+2);
        assert(*getmemref(&apr->membus,01700,1,NULL)==FW);
        assert(*getmemref(&apr->membus,01600,1,NULL)==01600+stream_count);
        for(j=0;j<stream_count;++j) assert(*getmemref(&apr->membus,01601+j,1,NULL)==stream_words[j]);
        assert(*getmemref(&apr->membus,01601+stream_count,1,NULL)==01234567);
        if(binary_device==PTP) {
            close(tape_pipe[1]); tape_pipe[1]=-1;
            for(j=0;j<stream_count;++j) assert(read(tape_pipe[0],&c,1)==1 && c==(0200|(stream_words[j]&077)));
        }
        assert(read(tape_pipe[0],&c,1)==0);
        assert(*getmemref(&apr->membus,1,1,NULL)==a && *getmemref(&apr->membus,2,1,NULL)==initial_low);
        elapsed=second-first; observe_pi=0; goto cleanup;
    }
    if (observe_pi == 14) {
        unsigned int ch=context->pi_winner, ov=context->block_overflow;
        unsigned char c;
        assert(second && next_pc == want_pc && binary_phase == 2);
        assert(pi_count == 1 && pi_entries == 1 && pi_sequence[0] == (0200>>ch));
        assert(!pi_hold_at_accept[0] && block_vector_count == 1+ov && !block_vectors[0]);
        if (ov) assert(block_vectors[1] == 1);
        assert(!apr->pih && !apr->pir && !apr->pi_req && !apr->pi_cyc && apr->pi_active);
        assert(!apr->iobus.dev[PTR].req && !((Ptr *)pi_device)->busy && !((Ptr *)pi_device)->flag);
        assert(*getmemref(&apr->membus, 01400+010*ch, 1, NULL) == (ov ? entry+2 : FW));
        assert(*getmemref(&apr->membus, 01600, 1, NULL) == (((word)(ov ? 0 : 0777777)<<18)|01601));
        assert(*getmemref(&apr->membus, 01601, 1, NULL) == 0123456701234ULL);
        assert(*getmemref(&apr->membus, 01602, 1, NULL) == (0460|ch));
        assert(read(resume_pipe[0], &c, 1) == 0);
        assert(*getmemref(&apr->membus, 1, 1, NULL) == a);
        assert(*getmemref(&apr->membus, 2, 1, NULL) == initial_low);
        elapsed = second-first;
        observe_pi = 0;
        goto cleanup;
    }
    if (observe_pi == 13) {
        unsigned char c;
        assert(second && next_pc == want_pc && !pi_count && !uuo_count);
        assert(!apr->pi_active && !apr->pih && !apr->pir && !apr->pi_req);
        if (binary_device == PTR) {
            Ptr *ptr = (Ptr *)pi_device;
            assert(*getmemref(&apr->membus, 01600, 1, NULL) == 0451);
            assert(*getmemref(&apr->membus, 01601, 1, NULL) == 0123456701234ULL);
            assert(*getmemref(&apr->membus, 01602, 1, NULL) == (binary_length == 6 ? 0451 : 0461));
            assert(*getmemref(&apr->membus, 01603, 1, NULL) == (binary_length == 6 ? 0765432107654ULL : FW));
            assert(*getmemref(&apr->membus, 01604, 1, NULL) == 0461);
            assert(ptr->busy && !ptr->flag && !apr->iobus.dev[PTR].req);
            assert(read(tape_pipe[0], &c, 1) == 0);
        } else {
            assert(*getmemref(&apr->membus, 01602, 1, NULL) == 051);
            assert(*getmemref(&apr->membus, 01603, 1, NULL) == 051);
            close(tape_pipe[1]); tape_pipe[1] = -1;
            assert(read(tape_pipe[0], &c, 1) == 1 && c == 0277);
            assert(read(tape_pipe[0], &c, 1) == 1 && c == 0200);
            assert(read(tape_pipe[0], &c, 1) == 0);
        }
        assert(*getmemref(&apr->membus, 1, 1, NULL) == a);
        assert(*getmemref(&apr->membus, 2, 1, NULL) == initial_low);
        elapsed = second-first;
        observe_pi = 0;
        goto cleanup;
    }
    if (observe_pi == 11) {
        unsigned int p = context->pi_winner, r = context->pi_post;
        unsigned int hi = p < r ? p : r, lo = p < r ? r : p, ch;
        assert(second && next_pc == want_pc && pi_count == pi_expected_entries);
        assert(pi_sequence[0] == (0200 >> hi) && !pi_hold_at_accept[0]);
        if (p != r) assert(pi_sequence[1] == (0200 >> lo) && !pi_hold_at_accept[1]);
        assert(!apr->pih && !apr->pir && !apr->pi_req && !apr->pi_cyc);
        assert(apr->pi_active && apr->pio == 0177 && !uuo_count && !apr->ex_user);
        assert(!apr->iobus.dev[PTP].req && !apr->iobus.dev[PTR].req && !(apr->iobus.c34 & 0177));
        assert(!((Ptp *)pi_device)->flag && !((Ptp *)pi_device)->pia);
        assert(!((Ptr *)second_device)->flag && !((Ptr *)second_device)->pia);
        for (ch = 1; ch <= 7; ++ch) {
            word link = ch == hi ? entry+3 : ch == lo ? F3 | (word)(entry+3) : FW;
            assert(*getmemref(&apr->membus, 01400+010*ch, 1, NULL) == link);
        }
        assert(*getmemref(&apr->membus, 1, 1, NULL) == a);
        assert(*getmemref(&apr->membus, 2, 1, NULL) == initial_low);
        elapsed = second-first;
        if (ticks) {
            assert(elapsed == ticks);
            assert(pi_entry_ticks[0]-first == (mode == ALL_FAST ? 12381 : 16853));
            if (p != r) assert(pi_entry_ticks[1]-first == (mode == ALL_FAST ? 36382 : 40854));
        }
        if (device_contention_reference)
            fprintf(device_contention_reference, "%s\t%u\t%u\t%06o\t%06o\t%llu\t%llu\t%llu\n", memory_names[mode], p, r, entry, next_pc, (unsigned long long)(pi_entry_ticks[0]-first), (unsigned long long)(p == r ? 0 : pi_entry_ticks[1]-first), (unsigned long long)elapsed);
        observe_pi = 0;
        goto cleanup;
    }
    if (observe_pi == 10) {
        word status = *getmemref(&apr->membus, 01600, 1, NULL);
        assert(second && next_pc == want_pc && fetches == 3);
        assert(!pi_count && !pi_entries && !uuo_count && !apr->ex_user);
        assert(!apr->pih && !apr->pir && !apr->pi_req && !apr->pi_cyc);
        assert(apr->cpa_iot_user == context->permission_final);
        assert(status == (context->permission_final ? F20 : 0));
        assert(*getmemref(&apr->membus, 1, 1, NULL) == a);
        assert(*getmemref(&apr->membus, 2, 1, NULL) == initial_low);
        elapsed = second-first;
        if (ticks) assert(elapsed == ticks);
        if (permission_reference)
            fprintf(permission_reference, "%s\t%u\t%06o\t%u\t%06o\t%06o\t%012llo\t%llu\n", memory_names[mode], context->permission_initial, ea, context->permission_final, entry, next_pc, (unsigned long long)status, (unsigned long long)elapsed);
        observe_pi = 0;
        goto cleanup;
    }
    if (observe_pi == 9) {
        unsigned int dev = context->pi_post, fn = context->io_fn, variant = context->io_variant;
        unsigned int status, expected_status = fn == 4 ? 043 : fn <= 3 ? 020 : 010;
        word before = 0, after = 0, data = 0;
        assert(second && next_pc == want_pc && fetches == 2);
        assert(!pi_count && !pi_entries && !apr->pih && !apr->pir && !apr->pi_req && !apr->pi_cyc && !apr->pi_active);
        assert(!uuo_count && apr->ex_user == user);
        assert(apr->cpa_iot_user == !!context->io_allowed && apr->rlr == relocation);
        assert(*getmemref(&apr->membus, 1, 1, NULL) == a);
        assert(*getmemref(&apr->membus, 2, 1, NULL) == initial_low);
        if (dev == PTP) {
            Ptp *ptp = (Ptp *)pi_device;
            status = (ptp->b ? 040 : 0) | (ptp->busy ? 020 : 0) | (ptp->flag ? 010 : 0) | ptp->pia;
            if (fn == 2 || fn == 3) {
                unsigned char byte;
                assert(ptp->ptp == 0253);
                transfer_task.f(transfer_task.arg);
                close(tape_pipe[1]); tape_pipe[1] = -1;
                assert(read(tape_pipe[0], &byte, 1) == 1 && byte == 0253);
                assert(read(tape_pipe[0], &byte, 1) == 0);
            }
        } else {
            Ptr *ptr = (Ptr *)pi_device;
            unsigned char byte;
            status = (ptr->b ? 040 : 0) | (ptr->busy ? 020 : 0) | (ptr->flag ? 010 : 0) | ptr->pia;
            assert(read(tape_pipe[0], &byte, 1) == 0);
        }
        assert(status == expected_status);
        if (indexed) assert(*getmemref(&apr->membus, index_ac, 1, NULL) == 1);
        if (pointer) assert(*getmemref(&apr->membus, physical_pointer, 1, NULL) == ea);
        if (fn == 0 || fn == 2) {
            before = ((word)(variant ? 0777777 : 0777776) << 18) | ea;
            after = *getmemref(&apr->membus, physical_ea, 1, NULL);
            data = *getmemref(&apr->membus, physical_data, 1, NULL);
            assert(after == (((word)(variant ? 0 : 0777777) << 18) | (ea+1)) && data == 0253);
        } else if (fn == 1 || fn == 3 || fn == 5) {
            before = fn == 3 ? 0253 : FW;
            after = *getmemref(&apr->membus, physical_ea, 1, NULL);
            assert(after == (fn == 5 ? 010 : 0253));
        }
        if (user && relocation && physical_ea != ea && fn < 6 && fn != 4) {
            assert(*getmemref(&apr->membus, ea, 1, NULL) == 07654321);
            if (fn == 0 || fn == 2) assert(*getmemref(&apr->membus, ea+1, 1, NULL) == 01234567);
        }
        elapsed = second-first;
        if (ticks) assert(elapsed == ticks);
        FILE *out = user ? io_user_reference : io_reference;
        if (out) {
            fprintf(out, "%u\t%s\t%s\t%u\t%06o\t%012llo\t%06o\t%012llo\t%012llo\t%012llo\t%03o\t%06o\t%llu\t%s", fn, dev == PTP ? "PTP" : "PTR", memory_names[mode], variant, entry, (unsigned long long)encoded, ea, (unsigned long long)before, (unsigned long long)after, (unsigned long long)data, status, next_pc, (unsigned long long)elapsed, uuo_address_names[form]);
            if (user) fprintf(out, "\t%03o\t%06o\t%06o\t%06o", relocation, physical_entry, physical_ea, physical_data);
            fputc('\n', out);
        }
        observe_pi = 0;
        goto cleanup;
    }
    if (observe_pi == 8) {
        unsigned int dev = context->pi_post, ch = context->pi_winner;
        unsigned int h = 01400+010*ch, overflow = context->block_overflow;
        unsigned int mask = 0200 >> ch;
        assert(second && next_pc == want_pc);
        assert(pi_count == 1 && pi_entries == 1 && pi_sequence[0] == mask);
        assert(!pi_hold_at_accept[0]);
        assert(block_vector_count == 1+overflow && block_vectors[0] == 0);
        if (overflow) assert(block_vectors[1] == 1);
        assert(!apr->pih && !apr->pir && !apr->pi_req && !apr->pi_cyc);
        assert(!apr->iobus.dev[dev].req && !(apr->iobus.c34 & 0177));
        assert(*getmemref(&apr->membus, h, 1, NULL) == (overflow ? entry+1 : FW));
        assert(*getmemref(&apr->membus, 01600, 1, NULL) == (((word)(overflow ? 0 : 0777777) << 18) | 01601));
        assert(*getmemref(&apr->membus, 01601, 1, NULL) == 0253);
        if (dev == PTP) {
            unsigned char byte;
            Ptp *ptp = (Ptp *)pi_device;
            assert(ptp->ptp == 0253 && ptp->busy && !ptp->flag && ptp->pia == ch);
            /* Complete the physical device operation outside the CPU interval. */
            transfer_task.f(transfer_task.arg);
            assert(ptp->flag && !ptp->busy && apr->iobus.dev[dev].req == mask);
            close(tape_pipe[1]);
            tape_pipe[1] = -1;
            assert(read(tape_pipe[0], &byte, 1) == 1 && byte == 0253);
            assert(read(tape_pipe[0], &byte, 1) == 0);
        }
        else { unsigned char byte; assert(read(tape_pipe[0], &byte, 1) == 0); }
        assert(*getmemref(&apr->membus, 1, 1, NULL) == a);
        assert(*getmemref(&apr->membus, 2, 1, NULL) == initial_low);
        elapsed = second-first;
        if (ticks) { assert(elapsed == ticks); assert(pi_entry_ticks[0]-first == context->pi_accept_ticks); }
        if (pi_block_reference)
            fprintf(pi_block_reference, "%s\t%s\t%u\t%u\t%06o\t%06o\t%llu\t%llu\n", dev == PTP ? "BLKO" : "BLKI", memory_names[mode], ch, overflow, entry, next_pc, (unsigned long long)(pi_entry_ticks[0]-first), (unsigned long long)elapsed);
        observe_pi = 0;
        goto cleanup;
    }
    if (observe_pi == 6 || observe_pi == 7) {
        unsigned int dev = context->pi_post, ch = context->pi_winner;
        unsigned int h = 01400 + 010*ch;
        assert(second && next_pc == want_pc);
        assert(pi_count == 1 && pi_entries == 1);
        assert(pi_sequence[0] == (0200 >> ch) && !pi_hold_at_accept[0]);
        assert(!apr->pih && !apr->pir && !apr->pi_req && !apr->pi_cyc);
        assert(!apr->iobus.dev[dev].req && !(apr->iobus.c34 & 0177));
        assert(apr->pi_active && apr->pio == 0177 && !apr->ex_user && !uuo_count);
        assert(*getmemref(&apr->membus, h, 1, NULL) == (observe_pi == 7 ? transfer_pc : entry+1));
        assert(*getmemref(&apr->membus, 1, 1, NULL) == a);
        assert(*getmemref(&apr->membus, 2, 1, NULL) == initial_low);
        if (dev == PTP) assert(!((Ptp *)pi_device)->flag && !((Ptp *)pi_device)->pia);
        else assert(!((Ptr *)pi_device)->flag && !((Ptr *)pi_device)->pia);
        elapsed = second-first;
        if (ticks) {
            assert(elapsed == ticks);
            assert(pi_entry_ticks[0]-first == context->pi_accept_ticks);
        }
        if (observe_pi == 7) {
            unsigned char byte;
            assert(transfer_serviced && transfer_tick >= first && transfer_tick < pi_entry_ticks[0]);
            if (dev == PTP) {
                close(tape_pipe[1]);
                tape_pipe[1] = -1;
                assert(read(tape_pipe[0], &byte, 1) == 1 && byte == 0253);
                assert(read(tape_pipe[0], &byte, 1) == 0);
                assert(*getmemref(&apr->membus, 01600, 1, NULL) == 0253);
            } else {
                assert(*getmemref(&apr->membus, 01600, 1, NULL) == 0253);
                assert(read(tape_pipe[0], &byte, 1) == 0);
            }
            assert(transfer_tick-first == context->pi_accept_ticks-200 || !ticks);
            if (pi_transfer_reference)
                fprintf(pi_transfer_reference, "%s\t%s\t%u\t%06o\t%06o\t%06o\t%llu\t%llu\t%llu\n", dev == PTP ? "PTP" : "PTR", memory_names[mode], ch, entry, transfer_pc, next_pc, (unsigned long long)(transfer_tick-first), (unsigned long long)(pi_entry_ticks[0]-first), (unsigned long long)elapsed);
        } else if (pi_device_reference)
            fprintf(pi_device_reference, "%s\t%s\t%u\t%06o\t%06o\t%llu\t%llu\n", dev == PTP ? "PTP" : "PTR", memory_names[mode], ch, entry, next_pc, (unsigned long long)(pi_entry_ticks[0]-first), (unsigned long long)elapsed);
        observe_pi = 0;
        goto cleanup;
    }
    if (observe_pi == 5) {
        unsigned int h = 01400 + 010*context->pi_winner;
        unsigned int mask = 0200 >> context->pi_winner;
        assert(second && next_pc == want_pc);
        assert(pi_entries == 1 && pi_sequence[0] == mask && !pi_hold_at_accept[0]);
        assert(!apr->pih && !apr->pir && !apr->pi_req && !apr->pi_cyc);
        assert(apr->ex_user && apr->rlr == relocation && !uuo_count);
        assert(*getmemref(&apr->membus, h, 1, NULL) == (F5 | (word)entry));
        assert(*getmemref(&apr->membus, 1, 1, NULL) == 07654);
        assert(*getmemref(&apr->membus, 2, 1, NULL) == initial_low);
        if (relocation) {
            assert(*getmemref(&apr->membus, 040+2*context->pi_winner+(relocation<<10), 1, NULL) == FW);
            assert(*getmemref(&apr->membus, h+(relocation<<10), 1, NULL) == FW);
            if (entry >= 020) assert(*getmemref(&apr->membus, entry, 1, NULL) == instruction(0201, 1, 01234));
        }
        elapsed = second-first;
        if (ticks) {
            assert(elapsed == ticks);
            assert(pi_entry_ticks[0]-first == 200);
        }
        if (pi_user_reference) fprintf(pi_user_reference, "%s\t%u\t%03o\t%06o\t%06o\t%06o\t%llu\t%llu\n", memory_names[mode], context->pi_winner, relocation, entry, physical_entry, next_pc, (unsigned long long)(pi_entry_ticks[0]-first), (unsigned long long)elapsed);
        observe_pi = 0;
        goto cleanup;
    }
    if (observe_pi >= 3) {
        unsigned int hi = context->pi_winner, lo = context->pi_post;
        unsigned int h = 01400 + 010*hi, l = 01400 + 010*lo;
        unsigned int hm = 0200 >> hi, lm = 0200 >> lo;
        int nested = observe_pi == 3;
        assert(second && next_pc == want_pc);
        assert(pi_count == pi_expected_entries && pi_entries == pi_expected_entries);
        if (nested) {
            assert(pi_sequence[0] == lm && pi_sequence[1] == hm && pi_sequence[2] == hm);
            assert(pi_hold_at_accept[0] == 0 && pi_hold_at_accept[1] == lm && pi_hold_at_accept[2] == 0);
            assert(*getmemref(&apr->membus, h, 1, NULL) == (F3 | (word)(entry+2)));
            assert(*getmemref(&apr->membus, l, 1, NULL) == entry+1);
        } else {
            assert(pi_sequence[0] == hm && pi_sequence[1] == lm);
            assert(!pi_hold_at_accept[0] && !pi_hold_at_accept[1]);
            assert(*getmemref(&apr->membus, h, 1, NULL) == entry+1);
            assert(*getmemref(&apr->membus, l, 1, NULL) == (F3 | (word)(entry+1)));
        }
        assert(!apr->pih && !apr->pir && !apr->pi_req && !apr->pi_cyc);
        assert(apr->pi_active && apr->pio == 0177 && !apr->ex_user && !uuo_count);
        assert(*getmemref(&apr->membus, 1, 1, NULL) == a);
        assert(*getmemref(&apr->membus, 2, 1, NULL) == initial_low);
        elapsed = second-first;
        if (ticks) {
            assert(elapsed == ticks);
            assert(pi_entry_ticks[0]-first == (mode == ALL_FAST ? 3381U : 5751U));
            assert(pi_entry_ticks[1]-first == (nested ? (mode == ALL_FAST ? 18532U : 20902U) : (mode == ALL_FAST ? 27382U : 29752U)));
            if (nested) assert(pi_entry_ticks[2]-first == (mode == ALL_FAST ? 55114U : 60404U));
        }
        if (pi_sequence_reference)
            fprintf(pi_sequence_reference, "%s\t%s\t%u\t%u\t%06o\t%06o\t%llu\t%llu\t%llu\t%llu\n",
                nested ? "nested" : "deferred", memory_names[mode], hi, lo, entry, next_pc,
                (unsigned long long)(pi_entry_ticks[0]-first),
                (unsigned long long)(pi_entry_ticks[1]-first),
                (unsigned long long)(nested ? pi_entry_ticks[2]-first : 0), (unsigned long long)elapsed);
        observe_pi = 0;
        goto cleanup;
    }
    if (observe_pi) {
        unsigned int ch, winner = context->pi_winner;
        unsigned int mask = winner ? 0200 >> winner : 0;
        unsigned int held = context->pi_held | mask;
        unsigned int pending;
        if (context->pi_test == 2 && context->pi_enabled)
            for (ch = 0100; ch; ch >>= 1)
                if (held & ch) { held &= ~ch; break; }
        pending = context->pi_post & ~held;
        word link = (word)(entry + 1);
        assert(second && next_pc == want_pc);
        assert(pi_count == !!winner && pi_channel == mask);
        assert(apr->pih == held && apr->pir == pending);
        assert(apr->pi_active == context->pi_enabled && apr->pio == 0177);
        assert(!apr->ex_user && !apr->pi_cyc && !uuo_count);
        assert(*getmemref(&apr->membus, 1, 1, NULL) == a);
        assert(*getmemref(&apr->membus, 2, 1, NULL) == initial_low);
        for (ch = 1; ch <= 7; ++ch) {
            assert(*getmemref(&apr->membus, 040 + 2*ch, 1, NULL) == instruction(0264, 0, 01200 + 2*ch));
            assert(*getmemref(&apr->membus, 01200 + 2*ch, 1, NULL) == (ch == winner ? link : FW));
        }
        elapsed = second-first;
        if (ticks) {
            assert(elapsed == ticks);
            assert((winner ? pi_tick-first : 0) == context->pi_accept_ticks);
        }
        if (pi_reference)
            fprintf(pi_reference, "%s\t%s\t%06o\t%012llo\t%u\t%03o\t%03o\t%u\t%03o\t%03o\t%06o\t%llu\t%llu\n",
                name, memory_names[mode], entry, (unsigned long long)encoded,
                context->pi_enabled, context->pi_held, context->pi_post, winner,
                held, pending, next_pc, (unsigned long long)(winner ? pi_tick-first : 0),
                (unsigned long long)elapsed);
        observe_pi = 0;
        goto cleanup;
    }
        if(observe_fault && context->fault_depth) {
            unsigned int j, delta=user ? relocation<<10 : 0;
            for(j=0;j<context->fault_depth-1;++j) {
                word ptr=(1ULL<<22)|(j+1==context->fault_depth-1 ? ea : 0501+j);
                assert(*getmemref(&apr->membus,0500+j+delta,1,NULL)==ptr);
                if(delta) assert(*getmemref(&apr->membus,0500+j,1,NULL)==07654);
            }
        }
    if (observe_fault == 2) {
        word result = *getmemref(&apr->membus,1,1,NULL);
        unsigned int stage=context->fault_stage, wait=context->memory_disable;
        int nxm=context->fault==2;
        int trap=nxm && stage==1 && !wait;
        unsigned int want=trap ? 01301 : entry+((op==0202) || (nxm && !wait));
        word want_result=nxm && !wait && !trap ? (op==0200 ? 0 : op==0350 ? 1 : a) : a;
        assert(apr->pc==want && result==want_result);
        assert(apr->ex_user==(user && !trap) && uuo_count==(unsigned int)trap);
        assert(apr->pir==(wait ? context->pi_post : 2) && apr->iobus.dev[CPA].req==2);
        assert(!apr->pi_req && !apr->pi_cyc);
        assert(*getmemref(&apr->membus,040,1,NULL)==(trap ? 0 : FW));
        if(trap) assert(*getmemref(&apr->membus,01300,1,NULL)==((word)(entry+1)|(user ? F5 : 0)));
        assert(fault_count==1 && !pi_count && apr->pi_active==(context->fault_no_pi>=2) && apr->pih==context->pi_held);
        assert(apr->cpa_illeg_op == (context->fault==1));
        assert(apr->cpa_non_exist_mem == (context->fault==2));
        assert(fault_tick-request_tick==(context->fault==1 ? 150 : 100000));
        assert(*getmemref(&apr->membus,2,1,NULL)==initial_low);
        assert(*getmemref(&apr->membus,01200,1,NULL)==FW);
        assert(*getmemref(&apr->membus,02000,1,NULL)==07654321);
        assert(*getmemref(&apr->membus,04000,1,NULL)==01234567);
        if(context->memory_disable) {
            assert(!second && fetches==1 && apr->mc_rq && !apr->pulse);
        } else assert(second && fetches==2);
        if(context->fault_request_ticks) assert(fault_tick-first==context->fault_request_ticks);
        if(!wait && ticks) assert(second-first==ticks);
        if(!context->fault_depth && context->fault_no_pi==1 && fault_no_pi_reference) fprintf(fault_no_pi_reference,"%s\t%03o\t%s\t%u\t%03o\t%03o\t%u\t%u\t%06o\t%06o\t%012llo\t%06o\t%012llo\t%u\t%u\t%u\t%llu\t%llu\n",name,op,memory_names[mode],user,relocation,context->protection,context->fault_stage,context->memory_disable,entry,physical_entry,(unsigned long long)encoded,apr->pc,(unsigned long long)result,apr->ex_user,apr->pir,uuo_count,(unsigned long long)(fault_tick-first),(unsigned long long)(second ? second-first : 0));
        if (context->fault_no_pi>=2 && fault_stop_pi_reference)
            fprintf(fault_stop_pi_reference,"%s\t%03o\t%s\t%u\t%03o\t%03o\t%u\t%06o\t%06o\t%012llo\t%06o\t%012llo\t%03o\t%03o\t%llu\t%u\n",name,op,memory_names[mode],user,relocation,context->protection,stage,entry,physical_entry,(unsigned long long)encoded,apr->pc,(unsigned long long)result,apr->pih,apr->pir,(unsigned long long)(fault_tick-first),context->fault_depth ? context->fault_depth : stage==2);
        if(context->fault_depth && !wait && deep_fault_reference)
            fprintf(deep_fault_reference,"%s\t%s\t%u\t%03o\t%03o\t%u\t0\t%06o\t%06o\t%012llo\t%06o\t%012llo\t%012llo\t%llu\t%llu\t0\t%llu\n",name,memory_names[mode],user,relocation,context->protection,context->fault_depth,entry,physical_entry,(unsigned long long)encoded,apr->pc,(unsigned long long)result,(unsigned long long)FW,(unsigned long long)(request_tick-first),(unsigned long long)(fault_tick-first),(unsigned long long)(second-first));
        elapsed=second ? second-first : 0;
        observe_fault=0; goto cleanup;
    }
    if (observe_fault) {
        word link = *getmemref(&apr->membus, 01200, 1, NULL);
        unsigned int stage = context->fault_stage;
        int early = stage == 1 || stage == 2;
        word want_link = (word)(entry + (!early && (context->fault == 2 || op == 0202))) |
            (user ? F5 : 0);
        word result = context->fault == 2 && !early ?
            (op == 0200 ? 0 : op == 0350 ? 1 : a) : a;
        assert(fetches == (early && context->fault == 2 ? 2 : 3));
        assert(fault_count == 1 && pi_count == 1);
        assert(next_pc == want_pc && link == want_link);
        assert(*getmemref(&apr->membus, 1, 1, NULL) == result);
        assert(*getmemref(&apr->membus, 2, 1, NULL) == initial_low);
        assert(apr->cpa_illeg_op == (context->fault == 1));
        assert(apr->cpa_non_exist_mem == (context->fault == 2));
        assert(apr->pih == 2 && !apr->pir && !apr->pi_req && !apr->ex_user);
        assert(!uuo_count && *getmemref(&apr->membus, 040, 1, NULL) == FW);
        assert(*getmemref(&apr->membus, 054, 1, NULL) == instruction(0264, 0, 01200));
        assert(*getmemref(&apr->membus, 02000, 1, NULL) == 07654321);
        assert(*getmemref(&apr->membus, 04000, 1, NULL) == 01234567);
        assert(first <= request_tick && request_tick < fault_tick && fault_tick < pi_tick && pi_tick < second);
        assert(fault_tick - request_tick == (context->fault == 1 ? 150 : 100000));
        elapsed = second-first;
        if (ticks) {
            assert(elapsed == ticks);
            assert(request_tick-first == context->fault_request_ticks);
            assert(pi_tick-first == context->fault_pi_ticks);
        }
        if (!context->fault_depth && fault_reference)
            fprintf(fault_reference, "%s\t%03o\t%s\t%s\t%03o\t%03o\t%06o\t%06o\t%012llo\t%012llo\t%012llo\t%012llo\t%012llo\t%06o\t%llu\t%llu\t%llu\t%llu\t%s\n",
                name, op, memory_names[mode], user ? "user" : "executive",
                relocation, context->protection, entry, physical_entry,
                (unsigned long long)encoded, (unsigned long long)a,
                (unsigned long long)initial_low, (unsigned long long)result,
                (unsigned long long)link, next_pc,
                (unsigned long long)(request_tick-first),
                (unsigned long long)(fault_tick-first),
                (unsigned long long)(pi_tick-first), (unsigned long long)elapsed,
                stage == 1 ? "fetch" : stage == 2 ? "indirect" : stage == 3 ? "rmw" : "operand");
        if(context->fault_depth && deep_fault_reference)
            fprintf(deep_fault_reference,"%s\t%s\t%u\t%03o\t%03o\t%u\t1\t%06o\t%06o\t%012llo\t%06o\t%012llo\t%012llo\t%llu\t%llu\t%llu\t%llu\n",name,memory_names[mode],user,relocation,context->protection,context->fault_depth,entry,physical_entry,(unsigned long long)encoded,next_pc,(unsigned long long)result,(unsigned long long)link,(unsigned long long)(request_tick-first),(unsigned long long)(fault_tick-first),(unsigned long long)(pi_tick-first),(unsigned long long)elapsed);
        observe_fault = 0;
        goto cleanup;
    }
    if (fetches != 2 || *getmemref(&apr->membus, 1, 1, NULL) != expected) {
        fprintf(stderr, "%s: fetches %u, got %012llo expected %012llo\n",
            name, fetches, (unsigned long long)*getmemref(&apr->membus,1,1,NULL),
            (unsigned long long)expected);
        exit(1);
    }
    if (pair && *getmemref(&apr->membus, 2, 1, NULL) != low) {
        fprintf(stderr, "%s: incorrect second result word\n", name);
        exit(1);
    }
    if (next_pc != want_pc) {
        fprintf(stderr, "%s: next PC %06o expected %06o\n",
                name, next_pc, want_pc);
        exit(1);
    }
    if (context && context->check_memory &&
        *getmemref(&apr->membus, operand, 1, NULL) != context->memory_result) {
        fprintf(stderr, "%s: memory result %012llo expected %012llo\n", name,
                (unsigned long long)*getmemref(&apr->membus, operand, 1, NULL),
                (unsigned long long)context->memory_result);
        exit(1);
    }
    if (ticks && second - first != ticks) {
        fprintf(stderr, "%s: expected %u ticks, got %llu\n", name,
                ticks, (unsigned long long)(second - first));
        exit(1);
    }
    elapsed = second - first;
    if (context && context->uuo) {
        word saved = *getmemref(&apr->membus, 040, 1, NULL);
        word link = *getmemref(&apr->membus, 01200, 1, NULL);
        if (saved != saved_word || link != ((word)(entry + 1) | (user ? F5 : 0)) ||
            apr->ex_user || apr->ex_ill_op || uuo_count != 1 ||
            (user && relocation &&
             *getmemref(&apr->membus, 040 + (relocation << 10), 1, NULL) != FW) ||
            (indexed && *getmemref(&apr->membus, 4, 1, NULL) != 1) ||
            (pointer && *getmemref(&apr->membus, physical_pointer, 1, NULL) != ea) ||
            (physical_pointer != pointer &&
             *getmemref(&apr->membus, pointer, 1, NULL) != 07654) ||
            uuo_vector_read <= first || uuo_vector_read >= second ||
            (context->uuo_entry_ticks && uuo_vector_read - first != context->uuo_entry_ticks) ||
            *getmemref(&apr->membus, 041, 1, NULL) != instruction(0264, 0, 01200)) {
            fprintf(stderr, "UUO %03o: saved %012llo link %012llo count %u\n",
                op, (unsigned long long)saved, (unsigned long long)link, uuo_count);
            exit(1);
        }
        if (context->io_trap == 2) {
            unsigned char byte;
            assert(*getmemref(&apr->membus, physical_ea, 1, NULL) == 0777776001234ULL);
            assert(*getmemref(&apr->membus, physical_data, 1, NULL) == 07654321);
            if (physical_ea != ea) assert(*getmemref(&apr->membus, ea, 1, NULL) == 01234567);
            if (context->pi_post == PTP) {
                Ptp *ptp = (Ptp *)pi_device;
                assert(ptp->flag && !ptp->busy && !ptp->pia && !ptp->b && !ptp->ptp);
                close(tape_pipe[1]); tape_pipe[1] = -1;
            } else {
                Ptr *ptr = (Ptr *)pi_device;
                assert(ptr->flag && !ptr->busy && !ptr->pia && !ptr->b && ptr->ptr == 0253);
            }
            assert(read(tape_pipe[0], &byte, 1) == 0);
            assert(!(apr->iobus.c34 & 0177) && !apr->cpa_iot_user);
        }
        FILE *out = context->io_trap == 2 ? io_attached_trap_reference : context->io_trap ? io_trap_reference : trap_reference;
        if (out) {
            fprintf(out, "%03o\t%s\t%06o\t%012llo\t%012llo\t%012llo\t%012llo\t%06o\t%llu\t%llu\t%llu\t%s\t%06o\t%03o\t%03o\t%s\t",
                op, memory_names[mode], entry, (unsigned long long)encoded,
                (unsigned long long)instruction(0264, 0, 01200),
                (unsigned long long)saved, (unsigned long long)link, next_pc,
                (unsigned long long)(uuo_vector_read - first),
                (unsigned long long)(second - uuo_vector_read),
                (unsigned long long)elapsed, user ? "user" : "executive",
                physical_entry, relocation, 0, uuo_address_names[form]);
            fputs(indexed ? "000000000001\t" : "-\t", out);
            if (pointer)
                fprintf(out, "%06o\t%06o\t%012llo\n",
                        pointer, physical_pointer, (unsigned long long)ea);
            else
                fputs("-\t-\t-\n", out);
        }
    } else if (reference) {
        fprintf(reference,
            "%u\t%03o\t%s\t%s\t%s\t%06o\t%012llo\t%012llo\t%012llo\t%012llo\t%012llo\t",
            ++sample, op, name, memory_names[mode],
            immediate ? "immediate" : "direct", entry,
            (unsigned long long)encoded, (unsigned long long)a,
            (unsigned long long)initial_low, (unsigned long long)b,
            (unsigned long long)expected);
        if (pair)
            fprintf(reference, "%012llo", (unsigned long long)low);
        else
            fputs("-", reference);
        fprintf(reference, "\t%llu\t%s\t%06o\t", (unsigned long long)elapsed,
            ticks ? "exact-baseline" : "sample", next_pc);
        if (immediate)
            fputs("-", reference);
        else
            fprintf(reference, "%06o", operand);
        if (context && context->check_memory)
            fprintf(reference, "\t%012llo\n", (unsigned long long)context->memory_result);
        else
            fputs("\t-\n", reference);
    }
    if (ticks && !(context && context->uuo))
        printf("%s\t%s\t%llu\n", name, memory_names[mode],
               (unsigned long long)elapsed);
cleanup:
    if (resume_pipe[0] >= 0) close(resume_pipe[0]);
    if (resume_pipe[1] >= 0) close(resume_pipe[1]);
    if (tape_pipe[0] >= 0) close(tape_pipe[0]);
    if (tape_pipe[1] >= 0) close(tape_pipe[1]);
    free(pi_device);
    free(second_device);
    chanfree(apr->clkchan);
    chanfree(apr->rptchan);
    chanfree(rtcchan);
    free(((CMem *)core->module)->filename);
    free(((CMem *)core->module)->core);
    free(core->module);
    free(core);
    if (fast) {
        free(fast->module);
        free(fast);
    }
    free(apr);
    return elapsed;
}

static uint64_t probe(const char *name, unsigned int op, word a, word b,
                  unsigned int immediate, word expected, word low, int pair,
                  enum memory_mode mode, unsigned int ticks, word initial_low)
{
    return probe_contextual(name, op, a, b, immediate, expected, low, pair,
                            mode, ticks, initial_low, NULL);
}

/* The branch fixtures use a nonsequential target. AOBJ inputs avoid
 * cross-half carry; the two cases straddle the sign transition. JSR
 * and JSP start with clear flags and save the following instruction.
 * JSA saves AC1 at E and jumps to E+1; JRA restores from the LH of AC1
 * and jumps to its own E. XCT executes one known MOVEI to AC1. */
static void control_probes(enum memory_mode mode)
{
    /* Logical ticks in execution order, one row per memory mode. */
    static const unsigned int ticks[4][9] = {
        {3190, 2151, 2491, 2850, 2581, 2200, 2300, 3200, 3360},
        {5560, 4521, 4861, 5220, 9071, 5650, 4670, 6170, 9270},
        {5560, 4521, 4861, 5220, 4951, 4570, 4670, 5570, 5730},
        {10350, 10350, 10350, 10350, 10350, 5650, 5650, 15050, 15050},
    };
    unsigned int sample_index = 0;
    unsigned int entry = mode == ALL_FAST ? 010 : 01000;
    unsigned int operand = mode == CORE_CODE_DATA || mode == ALL_CORE ? 01010 : 3;
    unsigned int target = entry + 3;
    const word seed = 0123456701234ULL;
    const word low = 0765432107654ULL;
    unsigned int op, negative;
    struct probe_context c = {1, target, entry + 1, 0, 0, 0, 0, 0, 0};
    for (op = 0252; op <= 0253; ++op) {
        for (negative = 0; negative <= 1; ++negative) {
            word a = ((word)(negative ? 0777776 : 0777777) << 18) | 5;
            word result = ((word)(negative ? 0777777 : 0) << 18) | 6;
            int taken = op == 0253 ? negative : !negative;
            c.next_pc = taken ? target : entry + 1;
            probe_contextual(op == 0252 ? "AOBJP" : "AOBJN", op,
                a, 0, 0, result, low, 1, mode, ticks[mode][sample_index++], low, &c);
        }
    }
    c.ac = 0; c.ea = operand; c.next_pc = entry + 1;
    c.check_memory = 1; c.memory_result = instruction(0201, 1, 7);
    probe_contextual("XCT-MOVEI", 0256, seed, c.memory_result, 0,
        7, low, 1, mode, ticks[mode][sample_index++], low, &c);
    c.next_pc = operand + 1; c.memory_result = entry + 1;
    probe_contextual("JSR", 0264, seed, 0, 0, seed, low, 1,
        mode, ticks[mode][sample_index++], low, &c);
    c.ac = 1; c.ea = target; c.next_pc = target; c.check_memory = 0;
    probe_contextual("JSP", 0265, seed, 0, 0, entry + 1, low, 1,
        mode, ticks[mode][sample_index++], low, &c);
    c.ea = operand; c.next_pc = operand + 1;
    c.check_memory = 1; c.memory_result = seed;
    probe_contextual("JSA", 0266, seed, 0, 0,
        ((word)operand << 18) | (entry + 1), low, 1, mode, ticks[mode][sample_index++], low, &c);
    c.ea = target; c.next_pc = target;
    probe_contextual("JRA", 0267, ((word)operand << 18) | 7, seed, 0,
        seed, low, 1, mode, ticks[mode][sample_index++], low, &c);
    assert(sample_index == 9);
}

/* Known exact positive operands; check both the accumulator and the
 * memory destination. The unselected second AC must be preserved. */
static void memory_probes(enum memory_mode mode)
{
    /* Logical ticks in execution order, one row per memory mode. */
    static const unsigned int ticks[4][11] = {
        {4202, 4722, 5606, 6126, 9162, 9682, 14267, 14787, 10332, 16806, 17136},
        {10542, 11062, 11946, 12466, 15502, 16022, 20607, 21127, 16672, 23146, 22996},
        {6572, 7092, 7976, 8496, 11532, 12052, 16637, 17157, 12702, 19176, 19506},
        {15242, 19942, 16646, 21346, 20202, 24902, 25307, 30007, 29832, 36306, 40856},
    };
    unsigned int sample_index = 0;
    static const struct {
        const char *name;
        unsigned int op;
        word a, b, result;
    } floating[] = {
        {"FADM", 0142, 0201400000000, 0202400000000, 0202600000000},
        {"FADB", 0143, 0201400000000, 0202400000000, 0202600000000},
        {"FSBM", 0152, 0202400000000, 0201400000000, 0201400000000},
        {"FSBB", 0153, 0202400000000, 0201400000000, 0201400000000},
        {"FMPM", 0162, 0201600000000, 0202400000000, 0202600000000},
        {"FMPB", 0163, 0201600000000, 0202400000000, 0202600000000},
        {"FDVM", 0172, 0202600000000, 0202400000000, 0201600000000},
        {"FDVB", 0173, 0202600000000, 0202400000000, 0201600000000},
    };
    unsigned int entry = mode == ALL_FAST ? 010 : 01000;
    unsigned int operand = mode == CORE_CODE_DATA || mode == ALL_CORE ? 01010 : 3;
    const word low = 0765432107654ULL;
    struct probe_context c = {1, operand, entry + 1, 1, 0, 0, 0, 0, 0};
    unsigned int i;
    for (i = 0; i < sizeof floating / sizeof floating[0]; ++i) {
        c.memory_result = floating[i].result;
        probe_contextual(floating[i].name, floating[i].op,
            floating[i].a, floating[i].b, 0,
            floating[i].op & 1 ? c.memory_result : floating[i].a,
            low, 1, mode, ticks[mode][sample_index++], low, &c);
    }
    c.memory_result = 0;
    probe_contextual("MULB", 0227, 17, 3, 0, 0, 51, 1,
        mode, ticks[mode][sample_index++], low, &c);
    c.memory_result = 5;
    probe_contextual("IDIVB", 0233, 17, 3, 0, 5, 2, 1,
        mode, ticks[mode][sample_index++], low, &c);
    probe_contextual("DIVB", 0237, 0, 3, 0, 5, 2, 1,
        mode, ticks[mode][sample_index++], 17, &c);
    assert(sample_index == 11);
}

/* Compare the updated signed result, not the input word. Exercise
 * negative, zero and positive outcomes, including both branch paths. */
static void branch_probes(enum memory_mode mode)
{
    /* Logical ticks in execution order, one row per memory mode. */
    static const unsigned int ticks[4][19] = {
        {2780, 2845, 3550, 2845, 2845, 3550, 2845, 2845, 3550, 2845, 3750, 3045, 3050, 3750, 3045, 3050, 3750, 3045, 3050},
        {5150, 5215, 5920, 5215, 5215, 5920, 5215, 5215, 5920, 5215, 6120, 5415, 5420, 6120, 5415, 5420, 6120, 5415, 5420},
        {5150, 5215, 5920, 5215, 5215, 5920, 5215, 5215, 5920, 5215, 6120, 5415, 5420, 6120, 5415, 5420, 6120, 5415, 5420},
        {10350, 10350, 10370, 10350, 10350, 10370, 10350, 10350, 10370, 10350, 10570, 10350, 10350, 10570, 10350, 10350, 10570, 10350, 10350},
    };
    unsigned int sample_index = 0;
    static const struct {
        const char *name;
        unsigned int op;
        int delta;
    } branches[] = {
        {"AOJE", 0342, 1}, {"AOJLE", 0343, 1}, {"AOJG", 0347, 1},
        {"SOJL", 0361, -1}, {"SOJE", 0362, -1}, {"SOJLE", 0363, -1},
    };
    unsigned int entry = mode == ALL_FAST ? 010 : 01000;
    unsigned int target = entry + 3;
    const word low = 0765432107654ULL;
    struct probe_context c = {1, target, target, 0, 0, 0, 0, 0, 0};
    unsigned int i;
    int result, taken;
    probe_contextual("JUMPA", 0324, 7, 0, 0, 7, low, 1,
        mode, ticks[mode][sample_index++], low, &c);
    for (i = 0; i < sizeof branches / sizeof branches[0]; ++i) {
        for (result = -1; result <= 1; ++result) {
            switch (branches[i].op & 7) {
            case 1: taken = result < 0; break;
            case 2: taken = result == 0; break;
            case 3: taken = result <= 0; break;
            case 7: taken = result > 0; break;
            default: abort();
            }
            c.next_pc = taken ? target : entry + 1;
            probe_contextual(branches[i].name, branches[i].op,
                (word)(result - branches[i].delta) & FW, 0, 0,
                (word)result & FW, low, 1, mode, ticks[mode][sample_index++], low, &c);
        }
    }
    assert(sample_index == 19);
}

/* All 64 standard UUO encodings share the fixed 040/041 dispatch.
 * Vector and linkage are in core in every case. The otherwise unused
 * data slot does not define another timing topology. */
static void uuo_probes(void)
{
    static const enum memory_mode modes[] = {ALL_FAST, CORE_CODE_DATA, ALL_CORE};
    const word a = 0123456701234ULL, low = 0765432107654ULL;
    struct probe_context c = {1, 01234, 01201, 0, 0, 1, 0, 0, 0};
    unsigned int m, op;
    static const unsigned int ticks[][2] = {
        {1830, 11130},
        {5750, 15050},
        {5750, 15050},
    };
    for (m = 0; m < sizeof modes / sizeof modes[0]; ++m) {
        c.uuo_entry_ticks = ticks[m][0];
        for (op = 0; op < 0100; ++op)
            probe_contextual("UUO", op, a, 0, 0, a, low, 1,
                modes[m], ticks[m][1], low, &c);
    }
    c.user = 1;
    for (c.relocation = 0; c.relocation <= 1; ++c.relocation) {
        for (m = 0; m < sizeof modes / sizeof modes[0]; ++m) {
            /* User core fetch adds relocation delay even with RLR=0.
             * Fast memory bypasses the relocation adder. */
            unsigned int extra = modes[m] == ALL_FAST ? 0 : 100;
            c.uuo_entry_ticks = ticks[m][0] + extra;
            for (op = 0; op < 0100; ++op)
                probe_contextual("UUO", op, a, 0, 0, a, low, 1,
                    modes[m], ticks[m][1] + extra, low, &c);
        }
    }
    /* Preserve the original direct rows, then append address variants.
     * Measured entry deltas for the fixed index/pointer inputs, in mode
     * order ALL_FAST, CORE_CODE_DATA, ALL_CORE. Core busy time can hide
     * fast index/pointer access; these are not universal EA formulas. */
    static const unsigned int extra_ticks[5][3] = {
        {670, 0, 4700}, {580, 0, 4700}, {4500, 4700, 4700},
        {1225, 0, 9400}, {5250, 4700, 9400},
    };
    for (c.address_form = 1; c.address_form < 6; ++c.address_form) {
        unsigned int state;
        for (state = 0; state < 3; ++state) {
            c.user = state != 0;
            c.relocation = state == 2;
            for (m = 0; m < sizeof modes / sizeof modes[0]; ++m) {
                unsigned int extra = extra_ticks[c.address_form - 1][m];
                if (c.user && modes[m] != ALL_FAST)
                    extra += 100;
                if (c.user && modes[m] == ALL_FAST &&
                    (c.address_form == 3 || c.address_form == 5))
                    extra += 100;
                c.uuo_entry_ticks = ticks[m][0] + extra;
                for (op = 0; op < 0100; ++op)
                    probe_contextual("UUO-address", op, a, 0, 0, a, low, 1,
                        modes[m], ticks[m][1] + extra, low, &c);
            }
        }
    }
    puts("AAP UUO dispatch: PASS (3456 cases)");
}

/* Read and write protection faults, and NXM with memory disable off.
 * User NXM crosses the installed 16K boundary after relocation; code
 * remains resident in the last installed page. */
/* Observe first instruction boundary without accepting an APR break. */
static void fault_no_pi_probes(void)
{
    const word a=0123456701234ULL, low=0765432107654ULL;
    struct probe_context c={0};
    unsigned int stage,state,mode,op,disable;
    unsigned int sample=0;
    /* Measured first-boundary intervals; zero end means pending bus wait. */
    static const unsigned int ticks[84][2]={
        {930, 1030},
        {1711, 1811},
        {3400, 3500},
        {4181, 4281},
        {3400, 3500},
        {8301, 8401},
        {930, 1030},
        {1711, 1811},
        {3400, 3500},
        {4181, 4281},
        {3400, 3500},
        {8301, 8401},
        {100780, 101651},
        {100780, 0},
        {101561, 101681},
        {101561, 0},
        {103150, 104021},
        {103150, 0},
        {103931, 104051},
        {103931, 0},
        {103150, 104351},
        {103150, 0},
        {108051, 108171},
        {108051, 0},
        {100780, 101651},
        {100780, 0},
        {101561, 101681},
        {101561, 0},
        {103250, 104121},
        {103250, 0},
        {104031, 104151},
        {104031, 0},
        {103250, 104451},
        {103250, 0},
        {108151, 108271},
        {108151, 0},
        {350, 450},
        {350, 450},
        {350, 450},
        {350, 450},
        {100200, 110800},
        {100200, 0},
        {100200, 110800},
        {100200, 0},
        {100200, 110800},
        {100200, 0},
        {100200, 110800},
        {100200, 0},
        {930, 1030},
        {3400, 3500},
        {3400, 3500},
        {930, 1030},
        {3400, 3500},
        {3400, 3500},
        {100780, 102231},
        {100780, 0},
        {103150, 104601},
        {103150, 0},
        {103150, 108850},
        {103150, 0},
        {100780, 102231},
        {100780, 0},
        {103250, 104701},
        {103250, 0},
        {103250, 108950},
        {103250, 0},
        {930, 1030},
        {3400, 3500},
        {3400, 3500},
        {930, 1030},
        {3400, 3500},
        {3400, 3500},
        {100780, 102680},
        {100780, 0},
        {103150, 105050},
        {103150, 0},
        {103150, 105380},
        {103150, 0},
        {100780, 102680},
        {100780, 0},
        {103250, 105150},
        {103250, 0},
        {103250, 105480},
        {103250, 0},
    };
    c.ac=1; c.fault_no_pi=1;
    for(stage=0;stage<4;++stage) {
        c.fault_stage=stage;
        for(state=0;state<4;++state) {
            c.user=state!=2; c.relocation=state==3 ? 017 : state==1;
            c.protection=state==3; c.fault=state<2 ? 1 : 2;
            c.ea=state==2 ? 040000 : 02000;
            for(mode=ALL_FAST;mode<=ALL_CORE;++mode) {
                if(mode==CORE_CODE || (stage==1 && mode==ALL_FAST)) continue;
                for(op=stage==3 ? 0350 : 0200;op<=(stage==0 ? 0202 : stage==3 ? 0350 : 0200);op+=2)
                    for(disable=0;disable<=(state>=2);++disable) {
                        c.memory_disable=disable;
                        c.fault_request_ticks=ticks[sample][0];
                        probe_contextual(c.fault==1 ? "protection" : "nxm",op,a,0,0,a,low,1,mode,ticks[sample++][1],low,&c);
                    }
            }
        }
    }
    assert(sample==84);
    puts("AAP APR faults with PI disabled: PASS (84 cases)");
}

/* Active PI does not release a stopped NXM cycle. Test no hold and
 * an existing channel-1 hold blocking a channel-7 request. */
static void fault_stop_pi_probes(void)
{
    const word a=0123456701234ULL, low=0765432107654ULL;
    struct probe_context c={0};
    unsigned int stage,state,mode,op,held;
    unsigned int sample=0;
    /* Both held and unheld variants have identical fault intervals. */
    static const unsigned int fault_ticks[40]={
        100780, 101561, 103150, 103931, 103150,
        108051, 100780, 101561, 103250, 104031,
        103250, 108151, 100200, 100200, 100200,
        100200, 100780, 103150, 103150, 100780,
        103250, 103250, 100780, 103150, 103150,
        100780, 103250, 103250, 103730, 107850,
        107850, 103830, 107950, 107950, 108430,
        112550, 112550, 108530, 112650, 112650,
    };
    c.ac=1; c.fault_no_pi=2; c.fault=2; c.memory_disable=1;
    for(stage=0;stage<4;++stage) {
        c.fault_stage=stage;
        for(state=2;state<4;++state) {
            c.user=state==3; c.relocation=state==3 ? 017 : 0;
            c.protection=state==3; c.ea=state==2 ? 040000 : 02000;
            for(mode=ALL_FAST;mode<=ALL_CORE;++mode) {
                if(mode==CORE_CODE || (stage==1 && mode==ALL_FAST)) continue;
                for(op=stage==3 ? 0350 : 0200;op<=(stage==0 ? 0202 : stage==3 ? 0350 : 0200);op+=2)
                    for(held=0;held<2;++held) {
                        c.pi_held=held ? 0100 : 0;
                        c.pi_post=held ? 1 : 0;
                        c.fault_request_ticks=fault_ticks[sample++/2];
                        probe_contextual("nxm",op,a,0,0,a,low,1,mode,0,low,&c);
                    }
            }
        }
    }
    c.fault_stage=2;
    for(c.fault_depth=2;c.fault_depth<=3;++c.fault_depth)
        for(state=2;state<4;++state) {
            c.user=state==3; c.relocation=state==3 ? 017 : 0;
            c.protection=state==3; c.ea=state==2 ? 040000 : 02000;
            for(mode=ALL_FAST;mode<=ALL_CORE;++mode) {
                if(mode==CORE_CODE) continue;
                for(held=0;held<2;++held) {
                    c.pi_held=held ? 0100 : 0; c.pi_post=held ? 1 : 0;
                    c.fault_request_ticks=fault_ticks[sample++/2];
                    probe_contextual("nxm",0200,a,0,0,a,low,1,mode,0,low,&c);
                }
            }
        }
    assert(sample==80);
    puts("AAP memory-stop with active PI: PASS (80 cases)");
}

/* Fault at the final indirect read after valid core pointers. */
static void deep_fault_probes(void)
{
    const word a=0123456701234ULL, low=0765432107654ULL;
    struct probe_context c={0};
    unsigned int state,mode,active;
    unsigned int sample=0;
    static const unsigned int ticks[72][3]={
        {3980, 0, 4080},
        {3830, 4280, 11030},
        {8100, 0, 8200},
        {7950, 8400, 15150},
        {8100, 0, 8200},
        {7950, 8400, 15150},
        {3980, 0, 4080},
        {3830, 4280, 11030},
        {8100, 0, 8200},
        {7950, 8400, 15150},
        {8100, 0, 8200},
        {7950, 8400, 15150},
        {103730, 0, 105181},
        {3730, 103980, 109630},
        {107850, 0, 109301},
        {7850, 108100, 113750},
        {107850, 0, 113550},
        {7850, 108100, 113750},
        {103830, 0, 105281},
        {3830, 104080, 109730},
        {107950, 0, 109401},
        {7950, 108200, 113850},
        {107950, 0, 113650},
        {7950, 108200, 113850},
        {8680, 0, 8780},
        {8530, 8980, 15730},
        {12800, 0, 12900},
        {12650, 13100, 19850},
        {12800, 0, 12900},
        {12650, 13100, 19850},
        {8680, 0, 8780},
        {8530, 8980, 15730},
        {12800, 0, 12900},
        {12650, 13100, 19850},
        {12800, 0, 12900},
        {12650, 13100, 19850},
        {108430, 0, 109881},
        {8430, 108680, 114330},
        {112550, 0, 114001},
        {12550, 112800, 118450},
        {112550, 0, 118250},
        {12550, 112800, 118450},
        {108530, 0, 109981},
        {8530, 108780, 114430},
        {112650, 0, 114101},
        {12650, 112900, 118550},
        {112650, 0, 118350},
        {12650, 112900, 118550},
        {13380, 0, 13480},
        {13230, 13680, 20430},
        {17500, 0, 17600},
        {17350, 17800, 24550},
        {17500, 0, 17600},
        {17350, 17800, 24550},
        {13380, 0, 13480},
        {13230, 13680, 20430},
        {17500, 0, 17600},
        {17350, 17800, 24550},
        {17500, 0, 17600},
        {17350, 17800, 24550},
        {113130, 0, 114581},
        {13130, 113380, 119030},
        {117250, 0, 118701},
        {17250, 117500, 123150},
        {117250, 0, 122950},
        {17250, 117500, 123150},
        {113230, 0, 114681},
        {13230, 113480, 119130},
        {117350, 0, 118801},
        {17350, 117600, 123250},
        {117350, 0, 123050},
        {17350, 117600, 123250},
    };
    c.ac=1; c.fault_stage=2; c.next_pc=01201;
    for(c.fault_depth=2;c.fault_depth<=4;++c.fault_depth)
        for(state=0;state<4;++state) {
            c.user=state!=2; c.relocation=state==3 ? 017 : state==1;
            c.protection=state==3; c.fault=state<2 ? 1 : 2;
            c.ea=state==2 ? 040000 : 02000;
            for(mode=ALL_FAST;mode<=ALL_CORE;++mode) {
                if(mode==CORE_CODE) continue;
                for(active=0;active<2;++active) {
                    c.fault_no_pi=!active;
                    c.fault_request_ticks=ticks[sample][0];
                    c.fault_pi_ticks=ticks[sample][1];
                    probe_contextual(c.fault==1 ? "protection" : "nxm",0200,a,0,0,a,low,1,mode,ticks[sample++][2],low,&c);
                }
            }
        }
    assert(sample==72);
    puts("AAP deep indirect faults: PASS (72 cases)");
}

static void fault_probes(void)
{
    const word a = 0123456701234ULL, low = 0765432107654ULL;
    struct probe_context c = {0};
    unsigned int mode, op, state;
    static const unsigned int ticks[56][3] = {
        {780, 1230, 6880},
        {1561, 2011, 7661},
        {3250, 3700, 10450},
        {4031, 4481, 10450},
        {3250, 3700, 10450},
        {8151, 8601, 15150},
        {780, 1230, 6880},
        {1561, 2011, 7661},
        {3250, 3700, 10450},
        {4031, 4481, 10450},
        {3250, 3700, 10450},
        {8151, 8601, 15150},
        {780, 101851, 107501},
        {1561, 101881, 107531},
        {3150, 104221, 109871},
        {3931, 104251, 109901},
        {3150, 104551, 113751},
        {8051, 108371, 114021},
        {780, 101851, 107501},
        {1561, 101881, 107531},
        {3250, 104321, 109971},
        {4031, 104351, 110001},
        {3250, 104651, 113851},
        {8151, 108471, 114121},
        {200, 650, 6300},
        {200, 650, 6300},
        {200, 650, 6300},
        {200, 650, 6300},
        {200, 100450, 106100},
        {200, 100450, 106100},
        {200, 100450, 106100},
        {200, 100450, 106100},
        {780, 1230, 6880},
        {3250, 3700, 10450},
        {3250, 3700, 10450},
        {780, 1230, 6880},
        {3250, 3700, 10450},
        {3250, 3700, 10450},
        {780, 101030, 106680},
        {3150, 103400, 109050},
        {3150, 103400, 109050},
        {780, 101030, 106680},
        {3250, 103500, 109150},
        {3250, 103500, 109150},
        {780, 1230, 6880},
        {3250, 3700, 10450},
        {3250, 3700, 10450},
        {780, 1230, 6880},
        {3250, 3700, 10450},
        {3250, 3700, 10450},
        {780, 102880, 108530},
        {3150, 105250, 110900},
        {3150, 105580, 114780},
        {780, 102880, 108530},
        {3250, 105350, 111000},
        {3250, 105680, 114880},
    };
    unsigned int sample_index = 0;
    c.ac = 1;
    c.next_pc = 01201;
    for (state = 0; state < 4; ++state) {
        c.user = state != 2;
        c.relocation = state == 3 ? 017 : state == 1;
        c.protection = state == 3;
        c.fault = state < 2 ? 1 : 2;
        c.ea = state == 2 ? 040000 : 02000;
        for (mode = ALL_FAST; mode <= ALL_CORE; ++mode) {
            if (mode == CORE_CODE) continue;
            for (op = 0200; op <= 0202; op += 2) {
                c.fault_request_ticks = ticks[sample_index][0];
                c.fault_pi_ticks = ticks[sample_index][1];
                probe_contextual(c.fault == 1 ? "protection" : "nxm", op,
                    a, 0, 0, a, low, 1, mode, ticks[sample_index][2], low, &c);
                ++sample_index;
            }
        }
    }
    assert(sample_index == 24);
    puts("AAP APR fault dispatch: PASS (24 cases)");
    for (c.fault_stage = 1; c.fault_stage <= 3; ++c.fault_stage) {
        for (state = 0; state < 4; ++state) {
            c.user = state != 2;
            c.relocation = state == 3 ? 017 : state == 1;
            c.protection = state == 3;
            c.fault = state < 2 ? 1 : 2;
            c.ea = state == 2 ? 040000 : 02000;
            for (mode = ALL_FAST; mode <= ALL_CORE; ++mode) {
                if (mode == CORE_CODE || (c.fault_stage == 1 && mode == ALL_FAST)) continue;
                c.fault_request_ticks = ticks[sample_index][0];
                c.fault_pi_ticks = ticks[sample_index][1];
                probe_contextual(c.fault == 1 ? "protection" : "nxm",
                    c.fault_stage == 3 ? 0350 : 0200,
                    a, 0, 0, a, low, 1, mode, ticks[sample_index][2], low, &c);
                ++sample_index;
            }
        }
    }
    assert(sample_index == 56);
    puts("AAP fetch/indirect/RMW faults: PASS (32 cases)");
}

/* Single software requests and competing/blocked requests. The oracle
 * selects the highest posted channel strictly above the highest hold.
 * Start in executive mode: CONO PI is privileged. */
static void pi_probes(void)
{
    const word a = 0123456701234ULL, low = 0765432107654ULL;
    struct probe_context c = {0};
    unsigned int mode, ch, scenario, i;
    /* Fixed CONO and JEN interval baselines, by actual code residence. */
    unsigned int ticks, accept;
    c.pi_test = 1;
    c.ac = 12; /* CONO PI: opcode 700, combined device/function AC=014. */
    for (mode = ALL_FAST; mode <= ALL_CORE; ++mode) {
        if (mode == CORE_CODE) continue;
        for (scenario = 0; scenario < 5; ++scenario) {
            for (ch = 1; ch <= 7; ++ch) {
                unsigned int mask = 0200 >> ch;
                c.pi_enabled = scenario != 4;
                c.pi_held = scenario == 2 ? mask : scenario == 3 ? 1 : 0;
                c.pi_post = scenario == 0 ? mask : scenario == 1 ? mask | 1 :
                            scenario == 2 ? mask | (mask - 1) : mask;
                c.pi_winner = 0;
                for (i = 1; c.pi_enabled && i <= 7; ++i) {
                    unsigned int bit = 0200 >> i;
                    if (c.pi_held & bit) break;
                    if (c.pi_post & bit) { c.pi_winner = i; break; }
                }
                c.ea = 04000 | c.pi_post;
                c.next_pc = c.pi_winner ? 01201 + 2*c.pi_winner :
                            (mode == ALL_FAST ? 011 : 01001);
                accept = c.pi_winner ? (mode == ALL_FAST ? 3381 : 5751) : 0;
                ticks = c.pi_winner ? accept + 5650 : (mode == ALL_FAST ? 3181 : 5551);
                c.pi_accept_ticks = accept;
                probe_contextual("CONO-PI", 0700, a, 0, 0, a, low, 1,
                    mode, ticks, low, &c);
            }
        }
    }
    puts("AAP PI request/priority: PASS (105 cases)");
    /* JEN releases only the highest held channel when PI is active.
     * Exercise one held channel, nested holds, and disabled PI. */
    c.pi_test = 2;
    c.ac = 010;
    c.ea = c.next_pc = 01300;
    c.pi_post = c.pi_winner = 0;
    for (mode = ALL_FAST; mode <= ALL_CORE; ++mode) {
        if (mode == CORE_CODE) continue;
        for (scenario = 0; scenario < 3; ++scenario) {
            c.pi_enabled = scenario != 2;
            for (ch = 1; ch <= (scenario == 1 ? 6U : 7U); ++ch) {
                c.pi_held = (0200 >> ch) | (scenario == 1 ? 1 : 0);
                c.pi_accept_ticks = 0;
                ticks = mode == ALL_FAST ? 1780 : 4150;
                probe_contextual("JEN", 0254, a, 0, 0, a, low, 1,
                    mode, ticks, low, &c);
            }
        }
    }
    puts("AAP PI return: PASS (60 cases)");
}

static void pi_sequence_probes(void)
{
    const word a = 0123456701234ULL, low = 0765432107654ULL;
    struct probe_context c = {0};
    unsigned int mode, hi, lo;
    c.pi_enabled = 1;
    c.ac = 12;
    for (c.pi_test = 3; c.pi_test <= 4; ++c.pi_test)
    for (mode = ALL_FAST; mode <= ALL_CORE; ++mode) {
        if (mode == CORE_CODE) continue;
        for (hi = 1; hi < 7; ++hi)
            for (lo = hi+1; lo <= 7; ++lo) {
                c.pi_winner = hi;
                c.pi_post = lo;
                c.ea = 04000 | (0200 >> (c.pi_test == 3 ? lo : hi));
                c.next_pc = mode == ALL_FAST ? 013 : 01003;
                unsigned int ticks = c.pi_test == 3 ?
                    (mode == ALL_FAST ? 79996 : 88206) :
                    (mode == ALL_FAST ? 48144 : 57053);
                probe_contextual("PI-sequence", 0700, a, 0, 0, a, low, 1,
                    mode, ticks, low, &c);
            }
    }
    puts("AAP nested/deferred PI sequences: PASS (126 cases)");
}

static void pi_user_probes(void)
{
    const word a = 0123456701234ULL, low = 0765432107654ULL;
    struct probe_context c = {0};
    unsigned int mode, ch, r;
    c.pi_test = 5;
    c.pi_enabled = c.user = c.ac = 1;
    c.ea = 07654;
    for (mode = ALL_FAST; mode <= ALL_CORE; ++mode) {
        if (mode == CORE_CODE) continue;
        for (r = 0; r <= 1; ++r)
            for (ch = 1; ch <= 7; ++ch) {
                c.relocation = r;
                c.pi_winner = ch;
                c.next_pc = mode == ALL_FAST ? 011 : 01001;
                probe_contextual("PI-user", 0201, a, 0, 0, a, low, 1, mode, mode == ALL_FAST ? 20051 : mode == ALL_CORE ? 24650 : 22971, low, &c);
            }
    }
    puts("AAP PI user return: PASS (42 cases)");
}

/* Ready flag is set by guest CONO, not by an artificial PIR deposit.
 * Device wake callbacks and the real IOBus request aggregation are used.
 * No tape transport or host event latency is included. */
static void pi_device_probes(void)
{
    const word a = 0123456701234ULL, low = 0765432107654ULL;
    struct probe_context c = {0};
    unsigned int mode, dev, ch;
    c.pi_test = 6;
    c.pi_enabled = 1;
    for (dev = PTP; dev <= PTR; ++dev)
        for (mode = ALL_FAST; mode <= ALL_CORE; ++mode) {
            if (mode == CORE_CODE) continue;
            for (ch = 1; ch <= 7; ++ch) {
                c.pi_post = dev;
                c.pi_winner = ch;
                c.next_pc = mode == ALL_FAST ? 012 : 01002;
                c.pi_accept_ticks = mode == ALL_FAST ? 3381 : 5751;
                probe_contextual("PI-device", 0700, a, 0, 0, a, low, 1, mode, mode == ALL_FAST ? 34513 : 39803, low, &c);
            }
        }
    puts("AAP external PTP/PTR PI: PASS (42 cases)");
}

static void pi_transfer_probes(void)
{
    const word a = 0123456701234ULL, low = 0765432107654ULL;
    struct probe_context c = {0};
    unsigned int mode, dev, ch;
    c.pi_test = 7;
    c.pi_enabled = 1;
    for (dev = PTP; dev <= PTR; ++dev)
        for (mode = ALL_FAST; mode <= ALL_CORE; ++mode) {
            if (mode == CORE_CODE) continue;
            for (ch = 1; ch <= 7; ++ch) {
                c.pi_post = dev;
                c.pi_winner = ch;
                c.next_pc = (mode == ALL_FAST ? 010 : 01000) + (dev == PTP ? 3 : 2);
                c.pi_accept_ticks = dev == PTP ? (mode == ALL_FAST ? 9312 : 15802) : (mode == ALL_FAST ? 3381 : 5751);
                probe_contextual("PI-transfer", 0700, a, 0, 0, a, low, 1, mode, mode != ALL_FAST ? 49854 : dev == PTP ? 40444 : 44564, low, &c);
            }
        }
    puts("AAP transfer completion PI: PASS (42 cases)");
}

static void pi_block_probes(void)
{
    const word a = 0123456701234ULL, low = 0765432107654ULL;
    struct probe_context c = {0};
    unsigned int mode, dev, ch, overflow;
    c.pi_test = 8;
    c.pi_enabled = 1;
    for (dev = PTP; dev <= PTR; ++dev)
        for (mode = ALL_FAST; mode <= ALL_CORE; ++mode) {
            if (mode == CORE_CODE) continue;
            for (overflow = 0; overflow <= 1; ++overflow)
                for (ch = 1; ch <= 7; ++ch) {
                    unsigned int ticks;
                    if (dev == PTP)
                        ticks = mode == ALL_FAST ? (overflow ? 38503 : 19908) : (overflow ? 43793 : 24648);
                    else
                        ticks = mode == ALL_FAST ? (overflow ? 40438 : 18093) : (overflow ? 45728 : 26583);
                    c.pi_post = dev;
                    c.pi_winner = ch;
                    c.block_overflow = overflow;
                    c.next_pc = (mode == ALL_FAST ? 010 : 01000)+2;
                    c.pi_accept_ticks = mode == ALL_FAST ? 3381 : 5751;
                    probe_contextual("PI-block", 0700, a, 0, 0, a, low, 1, mode, ticks, low, &c);
                }
        }
    puts("AAP BLKI/BLKO PI overflow: PASS (84 cases)");
}

/* Single executive I/O instruction, PI disabled. For input the real
 * reader service has supplied one byte before the measured IT0. */
static void io_probes(unsigned int user, unsigned int reloc)
{
    const word a = 0123456701234ULL, low = 0765432107654ULL;
    struct probe_context c = {0};
    unsigned int mode, fn, v, form;
    static const unsigned int ticks[4][12] = {
        {4736, 5056, 3601, 4696, 5016, 3561, 3181, 3601, 3880, 3880, 3880, 3880},
        {11531, 11876, 6301, 15446, 15791, 10051, 5551, 6301, 6250, 6250, 6250, 6250},
        {7106, 7426, 5971, 7066, 7386, 5931, 5551, 5971, 6250, 6250, 6250, 6250},
        {11531, 11876, 6301, 15446, 15791, 10051, 5551, 6301, 6250, 6250, 6250, 6250},
    };
    static const unsigned int extra[5][4][12] = {
        {
            {645, 645, 645, 645, 645, 645, 645, 645, 690, 710, 690, 710},
            {0, 0, 690, 0, 0, 0, 645, 690, 690, 710, 690, 710},
            {645, 645, 645, 645, 645, 645, 645, 645, 690, 710, 690, 710},
            {4700, 4700, 4810, 4700, 4700, 4700, 4765, 4810, 4810, 4830, 4810, 4830},
        },
        {
            {580, 580, 580, 580, 580, 580, 580, 580, 580, 580, 580, 580},
            {0, 0, 580, 0, 0, 0, 580, 580, 580, 580, 580, 580},
            {580, 580, 580, 580, 580, 580, 580, 580, 580, 580, 580, 580},
            {4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700},
        },
        {
            {2950, 2950, 2950, 2950, 2950, 2950, 2950, 2950, 2950, 2950, 2950, 2950},
            {4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700},
            {4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700},
            {4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700},
        },
        {
            {1225, 1225, 1225, 1225, 1225, 1225, 1225, 1225, 1225, 1225, 1225, 1225},
            {0, 0, 1225, 0, 0, 0, 1225, 1225, 1225, 1225, 1225, 1225},
            {1225, 1225, 1225, 1225, 1225, 1225, 1225, 1225, 1225, 1225, 1225, 1225},
            {9400, 9400, 9400, 9400, 9400, 9400, 9400, 9400, 9400, 9400, 9400, 9400},
        },
        {
            {3700, 3700, 3700, 3700, 3700, 3700, 3700, 3700, 3700, 3700, 3700, 3700},
            {4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700},
            {4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700, 4700},
            {9400, 9400, 9400, 9400, 9400, 9400, 9400, 9400, 9400, 9400, 9400, 9400},
        },
    };
    unsigned int n;
    c.pi_test = 9;
    c.user = c.io_allowed = user;
    c.relocation = reloc;
    for (form = 0; form < 6; ++form)
    for (mode = ALL_FAST; mode <= ALL_CORE; ++mode) {
        n = 0;
        c.address_form = form;
        for (fn = 0; fn < 8; ++fn)
            for (v = 0; v <= (fn == 0 || fn == 2 || fn >= 6); ++v) {
                unsigned int entry = mode == ALL_FAST ? 010 : 01000;
                c.pi_post = fn < 2 ? PTR : PTP;
                c.io_fn = fn;
                c.io_variant = v;
                c.ea = fn == 4 ? 043 : fn >= 6 ? (v ? 020 : 010) :
                    mode == CORE_CODE_DATA || mode == ALL_CORE ? 01010 : 3;
                c.next_pc = entry+1 + ((fn == 0 || fn == 2) ? !v : fn == 6 ? v : fn == 7 ? !v : 0);
                /* Observed user-mode overhead for these fixed layouts:
                 * core fetch/EA path, plus one store cycle for core input. */
                unsigned int user_ticks = user ?
                    100 * ((mode != ALL_FAST || form == 3 || form == 5) +
                    ((mode == CORE_CODE_DATA || mode == ALL_CORE) && (fn == 0 || fn == 1 || fn == 5))) : 0;
                probe_contextual("IO", 0700, a, 0, 0, a, low, 1, mode, ticks[mode][n] + (form ? extra[form-1][mode][n] : 0) + user_ticks, low, &c);
                ++n;
            }
        assert(n == 12);
    }
    puts(user ? "AAP permitted user I/O: PASS (288 cases)" : "AAP ordinary I/O: PASS (288 cases)");
}

/* User I/O without permission must dispatch via the physical UUO
 * vector, retaining the device/function and resolved effective address. */
static void io_trap_probes(unsigned int attached)
{
    const word a = 0123456701234ULL, low = 0765432107654ULL;
    struct probe_context c = {0};
    unsigned int mode, reloc, form, fn, dev;
    static const unsigned int entry_ticks[6][4] = {
        {1830, 5850, 0, 5850}, {2500, 5850, 0, 10550},
        {2410, 5850, 0, 10550}, {6430, 10550, 0, 10550},
        {3055, 5850, 0, 15250}, {7180, 10550, 0, 15250}
    };
    c.user = c.uuo = 1;
    c.io_trap = attached ? 2 : 1;
    c.ea = 01234;
    c.next_pc = 01201;
    for (mode = ALL_FAST; mode <= ALL_CORE; ++mode) {
        if (mode == CORE_CODE) continue;
        for (reloc = 0; reloc <= 1; ++reloc)
            for (form = 0; form < 6; ++form)
                for (dev = PTP; dev <= PTR; ++dev)
                    for (fn = 0; fn < 8; ++fn) {
                        word insn = iot_word(dev, fn, c.ea);
                        c.relocation = reloc;
                        c.pi_post = dev;
                        c.address_form = form;
                        c.ac = (insn >> 23) & 017;
                        c.uuo_entry_ticks = entry_ticks[form][mode];
                        probe_contextual("IO-trap", insn >> 27, a, 0, 0, a, low, 1, mode, c.uuo_entry_ticks + 9300, low, &c);
                    }
    }
    puts(attached ? "AAP attached user I/O traps: PASS (576 cases)" : "AAP user I/O traps: PASS (576 cases)");
}

/* AAP-specific diagnostic: these CONO bit assignments are disputed
 * by SIMH and historical documentation. Do not treat this as a
 * qualified cross-model architectural reference. */
static void permission_probes(void)
{
    const word a = 0123456701234ULL, low = 0765432107654ULL;
    struct probe_context c = {0};
    unsigned int mode, initial, action;
    c.pi_test = 10;
    c.ac = 4;
    for (mode = ALL_FAST; mode <= ALL_CORE; ++mode) {
        if (mode == CORE_CODE) continue;
        for (initial = 0; initial <= 1; ++initial)
            for (action = 0; action < 4; ++action) {
                c.permission_initial = initial;
                c.ea = ((action & 1) ? 040000 : 0) | ((action & 2) ? 0100000 : 0);
                /* DEC figure 4-13: IOB20 set, IOB21 clear.
                 * Combined masks are model diagnostics, not hardware proof. */
                c.permission_final = (action & 2) ? 1 : (action & 1) ? 0 : initial;
                c.next_pc = (mode == ALL_FAST ? 010 : 01000)+2;
                probe_contextual("APR-permission", 0700, a, 0, 0, a, low, 1, mode, mode == ALL_FAST ? 8431 : 11852, low, &c);
            }
    }
    puts("AAP APR CONO/CONI permission: PASS (24 cases)");
}

static void device_contention_probes(void)
{
    const word a = 0123456701234ULL, low = 0765432107654ULL;
    struct probe_context c = {0};
    unsigned int mode, p, r;
    c.pi_test = 11;
    c.ac = 4;
    for (mode = ALL_FAST; mode <= ALL_CORE; ++mode) {
        if (mode == CORE_CODE) continue;
        for (p = 1; p <= 7; ++p)
            for (r = 1; r <= 7; ++r) {
                word insn = iot_word(PTP, 4, 010|p);
                c.pi_winner = p;
                c.pi_post = r;
                c.ac = (insn >> 23) & 017;
                c.ea = 010|p;
                c.next_pc = (mode == ALL_FAST ? 010 : 01000)+4;
                probe_contextual("PI-device-contention", insn >> 27, a, 0, 0, a, low, 1, mode, mode == ALL_FAST ? (p == r ? 42814 : 61614) : (p == r ? 50206 : 69006), low, &c);
            }
    }
    puts("AAP competing PTR/PTP requests: PASS (147 cases)");
}

/* Execute the original maintenance test, not a reconstruction of its
 * flag tests. The observed end point precedes the next diagnostic. */
static void historical_permission_probe(void)
{
    static const struct { unsigned int address; word value; } image[] = {
#include "pdp6-part3-user-iot.inc"
    };
    Apr *apr = (Apr *)makeapr(0, NULL);
    Mem *core = makecoremem("/dev/null", 040000), *fast = makefastmem(0);
    unsigned int i;
    core->poweron(core); attachmem(core, 0, &apr->membus, 0);
    fast->poweron(fast); attachmem(fast, 0, &apr->membus, -1);
    rtcchan = chancreate(sizeof(RtcMsg), 20);
    apr_set_power(apr, 1); aprcycle(apr);
    for (i = 0; apr->pulse && i < 10000; ++i) aprcycle(apr);
    assert(!apr->pulse);
    for (i = 0; i < sizeof(image)/sizeof(image[0]); ++i)
        *getmemref(&apr->membus, image[i].address, 1, NULL) = image[i].value;
    current = apr;
    observe_pi = 12; observe_fault = 0;
    fetches = pi_count = pi_entries = pi_expected_entries = 0;
    first = second = 0; pi_target = 04307;
    apr->pc = 04210; apr->run = 1;
    pulse(apr, &it0, 1);
    for (i = 0; i < 10000 && !second && apr->pulse; ++i) aprcycle(apr);
    assert(second && next_pc == 04307 && !apr->ex_user && !apr->cpa_iot_user);
    assert(*getmemref(&apr->membus, 04275, 1, NULL) == 0004000004275ULL);
    assert(*getmemref(&apr->membus, 04303, 1, NULL) == 0040000004303ULL);
    current = NULL; observe_pi = 0;
    chanfree(apr->clkchan); chanfree(apr->rptchan); chanfree(rtcchan);
    free(((CMem *)core->module)->filename); free(((CMem *)core->module)->core);
    free(core->module); free(core); free(fast->module); free(fast); free(apr);
    puts("AAP original part3 user IOT diagnostic: PASS");
}

/* Binary reader accepts six marked characters per word. Test every
 * incomplete second-word length and an exact two-word input. The
 * punch produces one marked six-bit character per DATAO, not a word. */
static void binary_tape_probes(void)
{
    const word a = 0123456701234ULL, low = 0765432107654ULL;
    struct probe_context c = {0};
    unsigned int mode, length;
    c.pi_test = 13;
    for (mode = ALL_FAST; mode <= ALL_CORE; ++mode) {
        if (mode == CORE_CODE) continue;
        for (length = 0; length <= 7; ++length) {
            word insn;
            c.pi_post = length == 7 ? PTP : PTR;
            c.io_variant = length;
            c.ea = length == 7 ? 041 : 061;
            insn = iot_word(c.pi_post, 4, c.ea);
            c.ac = (insn >> 23) & 017;
            c.next_pc = (mode == ALL_FAST ? 010 : 01000) + (length == 7 ? 5 : 6);
            probe_contextual("binary-tape", insn >> 27, a, 0, 0, a, low, 1, mode, 0, low, &c);
        }
    }
    puts("AAP binary tape: PASS (21 reader, 3 punch cases)");
}

/* Incomplete input must remain busy until its remaining characters
 * arrive. Exercise actual PI BLKI, including the overflow vector. */
static void binary_resume_probes(void)
{
    const word a=0123456701234ULL, low=0765432107654ULL;
    struct probe_context c={0};
    unsigned int mode,ch,split,ov;
    c.pi_test=14; c.pi_enabled=1; c.pi_post=PTR;
    for (mode=ALL_FAST; mode<=ALL_CORE; ++mode) {
        if (mode==CORE_CODE) continue;
        for (ch=1; ch<=7; ++ch)
            for (split=0; split<6; ++split)
                for (ov=0; ov<2; ++ov) {
                    word insn=iot_word(PTR,4,060|ch);
                    c.ac=(insn>>23)&017; c.ea=060|ch;
                    c.pi_winner=ch; c.io_variant=split; c.block_overflow=ov;
                    c.next_pc=(mode==ALL_FAST ? 010 : 01000)+4;
                    probe_contextual("binary-resume",insn>>27,a,0,0,a,low,1,mode,0,low,&c);
                }
    }
    puts("AAP binary resume PI BLKI: PASS (252 cases)");
}

/* Interrupt-driven binary streams, including final count overflow. */
static void binary_stream_probes(void)
{
    const word a=0123456701234ULL, low=0765432107654ULL;
    const unsigned int lengths[]={2,3,6};
    struct probe_context c={0};
    unsigned int mode,ch,dev,i;
    c.pi_test=15; c.pi_enabled=1;
    for(mode=ALL_FAST;mode<=ALL_CORE;++mode) {
        if(mode==CORE_CODE) continue;
        for(dev=PTP;dev<=PTR;++dev)
            for(ch=1;ch<=7;++ch)
                for(i=0;i<sizeof(lengths)/sizeof(lengths[0]);++i) {
                    word insn=iot_word(dev,4,(dev==PTR ? 060 : 050)|ch);
                    c.ac=(insn>>23)&017; c.ea=(dev==PTR ? 060 : 050)|ch;
                    c.pi_post=dev; c.pi_winner=ch; c.io_variant=lengths[i];
                    c.next_pc=(mode==ALL_FAST ? 010 : 01000)+6;
                    probe_contextual("binary-stream",insn>>27,a,0,0,a,low,1,mode,0,low,&c);
                }
    }
    puts("AAP binary PI streams: PASS (126 cases)");
}

/* Reader clear or I/O reset must abort an incomplete binary item. */
static void binary_abort_probes(void)
{
    const word a=0123456701234ULL, low=0765432107654ULL;
    struct probe_context c={0};
    unsigned int mode,split,reset;
    c.pi_test=16; c.pi_post=PTR; c.ea=061; c.ac=(iot_word(PTR,4,061)>>23)&017;
    for(mode=ALL_FAST;mode<=ALL_CORE;++mode) {
        if(mode==CORE_CODE) continue;
        for(split=0;split<6;++split)
            for(reset=0;reset<2;++reset) {
                c.io_variant=split; c.block_overflow=reset;
                c.next_pc=(mode==ALL_FAST ? 010 : 01000)+8;
                probe_contextual("binary-abort",iot_word(PTR,4,061)>>27,a,0,0,a,low,1,mode,0,low,&c);
            }
    }
    puts("AAP binary reader abort: PASS (36 cases)");
}

/* PIO gates sampling, not an already latched request. */
static void device_latch_probes(void)
{
    const word a=0123456701234ULL, low=0765432107654ULL;
    struct probe_context c={0};
    unsigned int mode,ch,dev,variant;
    c.pi_test=17;
    for(mode=ALL_FAST;mode<=ALL_CORE;++mode) {
        if(mode==CORE_CODE) continue;
        for(dev=PTP;dev<=PTR;++dev)
            for(ch=1;ch<=7;++ch)
                for(variant=0;variant<3;++variant) {
                    word insn=iot_word(dev,4,010|ch);
                    c.ac=(insn>>23)&017; c.ea=010|ch;
                    c.pi_winner=ch; c.pi_post=dev; c.io_variant=variant;
                    c.next_pc=(mode==ALL_FAST ? 010 : 01000)+5;
                    probe_contextual("PI-device-latch",insn>>27,a,0,0,a,low,1,mode,0,low,&c);
                }
    }
    puts("AAP external PI latch: PASS (126 cases)");
}

/* An APR fault in a PI handler must obey the held-level priority. */
static void handler_fault_probes(void)
{
    const word a=0123456701234ULL, low=0765432107654ULL;
    struct probe_context c={0};
    unsigned int mode,outer,inner,variant;
    static const unsigned int intervals[3][2][3][3]={
        {{{115931, 130552, 156865}, {115931, 131132, 157445}, {115931, 131581, 157894}}, {{115931, 117002, 157065}, {115931, 116181, 167144}, {115931, 118031, 158094}}},
        {{{118301, 132922, 165774}, {118301, 133502, 166354}, {118301, 133951, 166803}}, {{118301, 119372, 165974}, {118301, 118551, 176053}, {118301, 120401, 167003}}},
        {{{118301, 137002, 169854}, {118301, 141501, 174353}, {118301, 138031, 170883}}, {{118301, 119702, 169854}, {118301, 118551, 176053}, {118301, 120731, 170883}}},
    };
    static const unsigned int same_intervals[3][3][3]={
        {{134731,149352,175665},{134731,149932,176245},{134731,150381,176694}},
        {{137101,151722,184574},{137101,152302,185154},{137101,152751,185603}},
        {{146501,165202,198054},{146501,169701,202553},{146501,166231,199083}},
    };
    c.pi_test=18; c.pi_enabled=1; c.ac=014;
    for(mode=ALL_FAST;mode<=ALL_CORE;++mode) {
        if(mode==CORE_CODE) continue;
        for(outer=1;outer<=7;++outer)
            for(inner=1;inner<=7;++inner) {
                for(variant=0;variant<3;++variant) {
                    c.pi_post=outer; c.pi_winner=inner; c.io_variant=variant;
                    c.ea=04000|(0200>>outer);
                    c.next_pc=(mode==ALL_FAST ? 010 : 01000)+3;
                    const unsigned int *t=outer==inner ? same_intervals[mode==ALL_CORE ? 2 : mode][variant] : intervals[mode==ALL_CORE ? 2 : mode][inner<outer][variant];
                    c.fault_request_ticks=t[0]; c.fault_pi_ticks=t[1];
                    probe_contextual("handler-fault",0700,a,0,0,a,low,1,mode,t[2],low,&c);
                }
            }
    }
    puts("AAP handler NXM: PASS (441 cases)");
}

/* All standard UUO opcodes inside an actual executive PI handler. */
static void handler_uuo_probes(void)
{
    const word a=0123456701234ULL, low=0765432107654ULL;
    struct probe_context c={0};
    unsigned int mode,ch,op;
    c.pi_test=19; c.pi_enabled=1; c.ac=014;
    for(mode=ALL_FAST;mode<=ALL_CORE;++mode) {
        if(mode==CORE_CODE) continue;
        for(ch=1;ch<=7;++ch) {
            c.pi_winner=ch; c.ea=04000|(0200>>ch);
            c.next_pc=(mode==ALL_FAST ? 010 : 01000)+2;
            for(op=0;op<0100;++op) {
                c.io_variant=op;
                probe_contextual("handler-uuo",0700,a,0,0,a,low,1,mode,
                                 mode==ALL_FAST ? 50912 : 56202,low,&c);
            }
        }
    }
    puts("AAP handler UUO: PASS (1344 cases)");
}

static uint64_t rng = 166;

static word random_word(void)
{
    rng ^= rng << 13;
    rng ^= rng >> 7;
    rng ^= rng << 17;
    return rng & FW;
}

int threadmain(int argc, char **argv)
{
    enum memory_mode core;
    unsigned int i;
    uint64_t sum_mul = 0, sum_div = 0;
    uint64_t full_div[2] = {0, 0}, fp[4] = {0, 0, 0, 0};
    uint64_t full_fp[2] = {0, 0};
    /* Preserve exact logical baselines for all four configurations.
     * The historical class figures are diagnostic, not pass limits. */
    static const struct reference_case {
        const char *name;
        unsigned int op;
        word left, right;
        unsigned int immediate;
        word result, low;
        int pair;
        unsigned int ticks[4];
    } fixed[] = {
        {"MOVE", 0200, 0, 7, 0, 7, 0, 0, {1981, 8471, 4351, 10350}},
        {"MOVEI", 0201, 0, 7, 1, 7, 0, 0, {1601, 3971, 3971, 5650}},
        {"ADD", 0270, 17, 3, 0, 20, 0, 0, {2651, 8661, 5021, 15050}},
        {"SUB", 0274, 17, 3, 0, 14, 0, 0, {2871, 8881, 5241, 15050}},
        {"IMUL", 0220, 17, 3, 0, 51, 0, 0, {9892, 15902, 12262, 20932}},
        {"IDIV", 0230, 17, 3, 0, 5, 2, 1, {16386, 22396, 18756, 31706}},
        {"AND", 0404, 7, 3, 0, 3, 0, 0, {2461, 8471, 4831, 15050}},
        {"ASH18", 0240, 1, 18, 1, 1UL<<18, 0, 0, {3630, 6000, 6000, 10450}},
        {"ROT18", 0241, 1, 18, 1, 1UL<<18, 0, 0, {3630, 6000, 6000, 10450}},
        {"LSH18", 0242, 1, 18, 1, 1UL<<18, 0, 0, {3630, 6000, 6000, 10450}},
        {"ASHC18", 0244, 1, 18, 1, 1UL<<18, 0, 1, {4530, 6900, 6900, 19850}},
        {"ROTC18", 0245, 1, 18, 1, 1UL<<18, 0, 1, {4530, 6900, 6900, 19850}},
        {"LSHC18", 0246, 1, 18, 1, 1UL<<18, 0, 1, {4530, 6900, 6900, 19850}},
        {"FAD", 0140, 0201400000000, 0202400000000, 0, 0202600000000, 0, 0,
            {4302, 10312, 6672, 15342}},
        {"FSB", 0150, 0202400000000, 0201400000000, 0, 0201400000000, 0, 0,
            {5706, 11716, 8076, 16746}},
        {"FMP", 0160, 0201600000000, 0202400000000, 0, 0202600000000, 0, 0,
            {9262, 15272, 11632, 20302}},
        {"FDV", 0170, 0202600000000, 0202400000000, 0, 0201600000000, 0, 0,
            {14367, 20377, 16737, 25407}},
    };
    /* The Type 166 uses memory operands and physical AR/MQ results
     * for the eight long forms, including the x45/x55/x65/x75 rounded
     * encodings. Expected words come from the existing independent
     * FAM/FDV result oracles, not the APR under test. */
    static const struct reference_case long_fixed[] = {
        {"FADL", 0141, 0201400000000, 0146400000000, 0,
            0201400000000, 0200000000000, 1, {6872, 12882, 9242, 22192}},
        {"FADRL", 0145, 0201400000000, 0146400000000, 0,
            0201400000001, 0200000000000, 1, {7587, 13597, 9957, 22907}},
        {"FSBL", 0151, 0202600000000, 0201400000001, 0,
            0201777777777, 0, 1, {5621, 11631, 7991, 20941}},
        {"FSBRL", 0155, 0202600000000, 0201400000001, 0,
            0201777777777, 0, 1, {5621, 11631, 7991, 20941}},
        {"FMPL", 0161, 0201400000001, 0201400000003, 0,
            0201400000004, 03000, 1, {11182, 17192, 13552, 26502}},
        {"FMPRL", 0165, 0201400000001, 0201400000003, 0,
            0201400000004, 03000, 1, {11182, 17192, 13552, 26502}},
        {"FDVL", 0171, 0201400000000, 0202600000000, 0,
            0177525252525, 0000200000000, 1, {22427, 28437, 24797, 37747}},
        {"FDVRL", 0175, 0201400000000, 0202600000000, 0,
            0177525252525, 0000200000000, 1, {22427, 28437, 24797, 37747}},
    };
    (void)argc; (void)argv;
    debugfp = stderr;
    {
        const char *path = getenv("AAP_REFERENCE_TSV");
        if (path && *path) {
            reference = fopen(path, "w");
            if (!reference) {
                perror(path);
                return 1;
            }
            fputs("case\topcode_octal\toperation\tmemory\taddressing\tpc_octal\tinstruction_octal\tac_before_octal\tac_next_before_octal\toperand_octal\tac_after_octal\tac_next_after_octal\tlogical_ticks\tstatus\tnext_pc_octal\tdata_address_octal\tdata_after_octal\n", reference);
        }
    }
    puts("instruction\tmemory\tticks");
    for (core = ALL_FAST; core <= ALL_CORE; ++core)
        for (i = 0; i < sizeof fixed / sizeof fixed[0]; ++i)
            probe(fixed[i].name, fixed[i].op, fixed[i].left, fixed[i].right,
                  fixed[i].immediate, fixed[i].result, fixed[i].low,
                  fixed[i].pair, core, fixed[i].ticks[core], 0);
    /* Sample the full positive 35-bit magnitude range for MUL and
     * signed 36-bit operands for IDIV. These are diagnostic samples,
     * not the unspecified distribution used in the DEC class table.
     * Products are split independently into base-2^18 partial terms. */
    for (i = 0; i < 32; ++i) {
        word a = random_word() & (F0 - 1);
        word b = random_word() & (F0 - 1);
        word l = (a & RT) * (b & RT);
        word m = (a >> 18) * (b & RT) + (b >> 18) * (a & RT);
        word h = (a >> 18) * (b >> 18);
        word tail = l + ((m & 0377777) << 18);
        word high = (h << 1) + (m >> 17) + (tail >> 35);
        word low = tail & (F0 - 1);
        int64_t x, y, q, rem;
        sum_mul += probe("MUL-sample", 0224, a, b, 0,
                         high, low, 1, ALL_FAST, 0, 0);
        x = (int64_t)random_word();
        y = (int64_t)random_word();
        if (x & F0) x -= (int64_t)FCRY;
        if (y & F0) y -= (int64_t)FCRY;
        if (!y) y = 1;
        if (x == -(int64_t)F0) x++;
        q = x / y;
        rem = x % y;
        sum_div += probe("IDIV-sample", 0230, (word)x & FW,
                         (word)y & FW, 0, (word)q & FW, (word)rem & FW,
                         1, ALL_FAST, 0, 0);
    }
    if (sum_mul != 458704 || sum_div != 629282) {
        fprintf(stderr, "sample cost totals changed: %llu %llu\n",
                (unsigned long long)sum_mul, (unsigned long long)sum_div);
        return 1;
    }
    printf("MUL positive sample mean: %.2f ticks (n=32)\n", sum_mul / 32.0);
    printf("IDIV signed sample mean: %.2f ticks (n=32)\n", sum_div / 32.0);
    /* Generate a nonzero high dividend word from an independently
     * known quotient and remainder. Unlike random single-word IDIV,
     * this exercises the ordinary DIV loop with nontrivial quotients. */
    for (i = 0; i < 32; ++i) {
        word d = (random_word() & 0777777777) | 01000000000;
        word q = (random_word() & 0777777777) | 01000000000;
        word r = random_word() % d;
        word n = q * d + r;
        full_div[0] += probe("DIV-positive-sample", 0234, n >> 35, d,
                             0, q, r, 1, ALL_FAST, 0, n & (F0 - 1));
        full_div[1] += probe("DIV-negative-divisor-sample", 0234,
                             n >> 35, (-d) & FW, 0, (-q) & FW, r,
                             1, ALL_FAST, 0, n & (F0 - 1));
    }
    /* Exact positive floating-point results, with alignment distances
     * spanning 1--26 bits. All products fit the 27-bit fraction without
     * rounding; use those exact products as the FDV dividends. */
    for (i = 0; i < 26; ++i) {
        unsigned int shift = i + 1;
        word one = ((word)129 << 27) | ((word)1 << 26);
        word fraction = ((word)1 << 26) >> shift;
        word small = ((word)(129 - shift) << 27) | ((word)1 << 26);
        word difference = ((word)128 << 27) |
                          (((word)1 << 27) - (fraction << 1));
        word a = ((random_word() & 63) + 64) << 20;
        word b = ((random_word() & 63) + 64) << 20;
        word product = a * b;
        word pa = ((word)129 << 27) | a;
        word pb = ((word)129 << 27) | b;
        word pp = product >= ((word)1 << 53) ?
                  ((word)130 << 27) | (product >> 27) :
                  ((word)129 << 27) | (product >> 26);
        fp[0] += probe("FAD-align-sample", 0140, one, small, 0,
                       one | fraction, 0, 0, ALL_FAST, 0, 0);
        fp[1] += probe("FSB-align-sample", 0150, one, small, 0,
                       difference, 0, 0, ALL_FAST, 0, 0);
        fp[2] += probe("FMP-exact-sample", 0160, pa, pb, 0,
                       pp, 0, 0, ALL_FAST, 0, 0);
        fp[3] += probe("FDV-exact-sample", 0170, pp, pb, 0,
                       pa, 0, 0, ALL_FAST, 0, 0);
    }
    printf("DIV positive/negative divisor totals: %llu %llu (n=32 each)\n",
           (unsigned long long)full_div[0], (unsigned long long)full_div[1]);
    printf("FAD/FSB/FMP/FDV totals: %llu %llu %llu %llu (n=26 each)\n",
           (unsigned long long)fp[0], (unsigned long long)fp[1],
           (unsigned long long)fp[2], (unsigned long long)fp[3]);
    /* Unrounded positive full-precision fractions. Independent
     * integer arithmetic fits in 54 bits, including the division
     * numerator. F-65 distinguishes FMP/FDV from rounded forms. */
    for (i = 0; i < 32; ++i) {
        word a = (random_word() & (((word)1 << 26) - 1)) |
                 ((word)1 << 26);
        word b = (random_word() & (((word)1 << 26) - 1)) |
                 ((word)1 << 26);
        word pa = ((word)129 << 27) | a;
        word pb = ((word)129 << 27) | b;
        word product = a * b;
        word pp = product >= ((word)1 << 53) ?
                  ((word)130 << 27) | (product >> 27) :
                  ((word)129 << 27) | (product >> 26);
        word pq = a >= b ?
                  ((word)129 << 27) | ((a << 26) / b) :
                  ((word)128 << 27) | ((a << 27) / b);
        full_fp[0] += probe("FMP-full-sample", 0160, pa, pb, 0,
                            pp, 0, 0, ALL_FAST, 0, 0);
        full_fp[1] += probe("FDV-full-sample", 0170, pa, pb, 0,
                            pq, 0, 0, ALL_FAST, 0, 0);
    }
    if (full_div[0] != 651342 || full_div[1] != 720377 ||
        fp[0] != 141427 || fp[1] != 172731 ||
        fp[2] != 259262 || fp[3] != 415497 ||
        full_fp[0] != 474834 || full_fp[1] != 643794) {
        fputs("Expanded arithmetic cost totals changed\n", stderr);
        return 1;
    }
    printf("FMP/FDV full precision totals: %llu %llu (n=32 each)\n",
           (unsigned long long)full_fp[0], (unsigned long long)full_fp[1]);
    for (core = ALL_FAST; core <= ALL_CORE; ++core)
        for (i = 0; i < sizeof long_fixed / sizeof long_fixed[0]; ++i)
            probe(long_fixed[i].name, long_fixed[i].op, long_fixed[i].left,
                  long_fixed[i].right, 0, long_fixed[i].result,
                  long_fixed[i].low, 1, core, long_fixed[i].ticks[core], 0);
    for (core = ALL_FAST; core <= ALL_CORE; ++core)
        control_probes(core);
    for (core = ALL_FAST; core <= ALL_CORE; ++core)
        memory_probes(core);
    for (core = ALL_FAST; core <= ALL_CORE; ++core)
        branch_probes(core);
    {
        const char *path = getenv("AAP_TRAP_REFERENCE_TSV");
        if (path && *path) {
            trap_reference = fopen(path, "w");
            if (!trap_reference) { perror(path); return 1; }
            fputs("opcode_octal\tmemory\tpc_octal\tinstruction_octal\tvector_instruction_octal\tsaved_040_octal\tlink_1200_octal\tnext_pc_octal\tentry_ticks\tvector_ticks\tlogical_ticks\tinitial_mode\tphysical_pc_octal\trelocation_page_octal\tprotection_page_octal\taddressing\tindex_word_octal\tpointer_logical_octal\tpointer_physical_octal\tpointer_word_octal\n", trap_reference);
        }
    }
    uuo_probes();
    {
        const char *path = getenv("AAP_FAULT_REFERENCE_TSV");
        if (path && *path) {
            fault_reference = fopen(path, "w");
            if (!fault_reference) { perror(path); return 1; }
            fputs("operation\topcode_octal\tmemory\tinitial_mode\trelocation_page_octal\tprotection_page_octal\tpc_octal\tphysical_pc_octal\tinstruction_octal\tac_before_octal\tac_next_before_octal\tac_after_octal\tlink_1200_octal\tnext_pc_octal\trequest_ticks\tfault_ticks\tpi_ticks\tlogical_ticks\tstage\n", fault_reference);
        }
    }
    fault_probes();
    {
        const char *path=getenv("AAP_FAULT_NO_PI_TSV");
        if(path && *path) {
            fault_no_pi_reference=fopen(path,"w");
            if(!fault_no_pi_reference) return 1;
            fputs("operation\topcode\tmemory\tuser\trelocation\tprotection\tstage\tmemory_disable\tpc\tphysical_pc\tinstruction\tnext_pc\tac1\tfinal_user\tpir\tuuo\tfault_ticks\tlogical_ticks\n",fault_no_pi_reference);
        }
    }
    fault_no_pi_probes();
    if(fault_no_pi_reference && (ferror(fault_no_pi_reference)||fclose(fault_no_pi_reference)!=0)) return 1;
    {
        const char *path=getenv("AAP_FAULT_STOP_PI_TSV");
        if(path && *path) {
            fault_stop_pi_reference=fopen(path,"w");
            if(!fault_stop_pi_reference) return 1;
            fputs("operation\topcode\tmemory\tuser\trelocation\tprotection\tstage\tpc\tphysical_pc\tinstruction\tnext_pc\tac1\tpih\tpir\tfault_ticks\tdepth\n",fault_stop_pi_reference);
        }
    }
    fault_stop_pi_probes();
    {
        const char *path=getenv("AAP_DEEP_FAULT_TSV");
        if(path && *path) {
            deep_fault_reference=fopen(path,"w");
            if(!deep_fault_reference) return 1;
            fputs("operation\tmemory\tuser\trelocation\tprotection\tdepth\tpi_enabled\tpc\tphysical_pc\tinstruction\tnext_pc\tac1\tlink\trequest_ticks\tfault_ticks\tpi_ticks\tlogical_ticks\n",deep_fault_reference);
        }
    }
    deep_fault_probes();
    if(deep_fault_reference && (ferror(deep_fault_reference)||fclose(deep_fault_reference)!=0)) return 1;
    if(fault_stop_pi_reference && (ferror(fault_stop_pi_reference)||fclose(fault_stop_pi_reference)!=0)) return 1;
    {
        const char *path = getenv("AAP_PI_REFERENCE_TSV");
        if (path && *path) {
            pi_reference = fopen(path, "w");
            if (!pi_reference) { perror(path); return 1; }
            fputs("operation\tmemory\tpc_octal\tinstruction_octal\tpi_enabled\tinitial_hold_octal\tposted_octal\twinner\tfinal_hold_octal\tfinal_pending_octal\tnext_pc_octal\taccept_ticks\tlogical_ticks\n", pi_reference);
        }
    }
    pi_probes();
    {
        const char *path = getenv("AAP_PI_SEQUENCE_TSV");
        if (path && *path) {
            pi_sequence_reference = fopen(path, "w");
            if (!pi_sequence_reference) { perror(path); return 1; }
            fputs("operation\tmemory\thigh_channel\tlow_channel\tpc_octal\tnext_pc_octal\tfirst_accept_ticks\tsecond_accept_ticks\trepeat_accept_ticks\tlogical_ticks\n", pi_sequence_reference);
        }
    }
    pi_sequence_probes();
    {
        const char *path = getenv("AAP_PI_USER_TSV");
        if (path && *path) {
            pi_user_reference = fopen(path, "w");
            if (!pi_user_reference) { perror(path); return 1; }
            fputs("memory\tchannel\trelocation_page_octal\tpc_octal\tphysical_pc_octal\tnext_pc_octal\taccept_ticks\tlogical_ticks\n", pi_user_reference);
        }
    }
    pi_user_probes();
    {
        const char *path = getenv("AAP_PI_DEVICE_TSV");
        if (path && *path) {
            pi_device_reference = fopen(path, "w");
            if (!pi_device_reference) { perror(path); return 1; }
            fputs("device\tmemory\tchannel\tpc_octal\tnext_pc_octal\taccept_ticks\tlogical_ticks\n", pi_device_reference);
        }
    }
    pi_device_probes();
    {
        const char *path = getenv("AAP_PI_TRANSFER_TSV");
        if (path && *path) {
            pi_transfer_reference = fopen(path, "w");
            if (!pi_transfer_reference) { perror(path); return 1; }
            fputs("device\tmemory\tchannel\tpc_octal\tcompletion_pc_octal\tnext_pc_octal\tcompletion_ticks\taccept_ticks\tlogical_ticks\n", pi_transfer_reference);
        }
    }
    pi_transfer_probes();
    {
        const char *path = getenv("AAP_PI_BLOCK_TSV");
        if (path && *path) {
            pi_block_reference = fopen(path, "w");
            if (!pi_block_reference) { perror(path); return 1; }
            fputs("operation\tmemory\tchannel\toverflow\tpc_octal\tnext_pc_octal\taccept_ticks\tlogical_ticks\n", pi_block_reference);
        }
    }
    pi_block_probes();
    {
        const char *path = getenv("AAP_IO_REFERENCE_TSV");
        if (path && *path) {
            io_reference = fopen(path, "w");
            if (!io_reference) { perror(path); return 1; }
            fputs("function\tdevice\tmemory\tvariant\tpc_octal\tinstruction_octal\tea_octal\toperand_before_octal\toperand_after_octal\tblock_data_octal\tstatus_octal\tnext_pc_octal\tlogical_ticks\taddressing\n", io_reference);
        }
    }
    io_probes(0, 0);
    {
        const char *path = getenv("AAP_IO_TRAP_TSV");
        if (path && *path) {
            io_trap_reference = fopen(path, "w");
            if (!io_trap_reference) { perror(path); return 1; }
            fputs("opcode_octal\tmemory\tpc_octal\tinstruction_octal\tvector_instruction_octal\tsaved_040_octal\tlink_1200_octal\tnext_pc_octal\tentry_ticks\tvector_ticks\tlogical_ticks\tinitial_mode\tphysical_pc_octal\trelocation_page_octal\tprotection_page_octal\taddressing\tindex_word_octal\tpointer_logical_octal\tpointer_physical_octal\tpointer_word_octal\n", io_trap_reference);
        }
    }
    io_trap_probes(0);
    if (io_trap_reference && (ferror(io_trap_reference) || fclose(io_trap_reference) != 0)) return 1;
    {
        const char *path = getenv("AAP_IO_USER_TSV");
        if (path && *path) {
            io_user_reference = fopen(path, "w");
            if (!io_user_reference) { perror(path); return 1; }
            fputs("function\tdevice\tmemory\tvariant\tpc_octal\tinstruction_octal\tea_octal\toperand_before_octal\toperand_after_octal\tblock_data_octal\tstatus_octal\tnext_pc_octal\tlogical_ticks\taddressing\trelocation_page_octal\tphysical_pc_octal\tphysical_ea_octal\tphysical_data_octal\n", io_user_reference);
        }
    }
    io_probes(1, 0);
    io_probes(1, 1);
    if (io_user_reference && (ferror(io_user_reference) || fclose(io_user_reference) != 0)) return 1;
    {
        const char *path = getenv("AAP_IO_ATTACHED_TRAP_TSV");
        if (path && *path) {
            io_attached_trap_reference = fopen(path, "w");
            if (!io_attached_trap_reference) { perror(path); return 1; }
            fputs("opcode_octal\tmemory\tpc_octal\tinstruction_octal\tvector_instruction_octal\tsaved_040_octal\tlink_1200_octal\tnext_pc_octal\tentry_ticks\tvector_ticks\tlogical_ticks\tinitial_mode\tphysical_pc_octal\trelocation_page_octal\tprotection_page_octal\taddressing\tindex_word_octal\tpointer_logical_octal\tpointer_physical_octal\tpointer_word_octal\n", io_attached_trap_reference);
        }
    }
    io_trap_probes(1);
    {
        const char *path = getenv("AAP_PERMISSION_TSV");
        if (path && *path) {
            permission_reference = fopen(path, "w");
            if (!permission_reference) { perror(path); return 1; }
            fputs("memory\tinitial_permission\tmask_octal\tfinal_permission\tpc_octal\tnext_pc_octal\tstatus_octal\tlogical_ticks\n", permission_reference);
        }
    }
    permission_probes();
    {
        const char *path = getenv("AAP_DEVICE_CONTENTION_TSV");
        if (path && *path) {
            device_contention_reference = fopen(path, "w");
            if (!device_contention_reference) { perror(path); return 1; }
            fputs("memory\tptp_channel\tptr_channel\tpc_octal\tnext_pc_octal\tfirst_accept_ticks\tsecond_accept_ticks\tlogical_ticks\n", device_contention_reference);
        }
    }
    device_contention_probes();
    device_latch_probes();
    {
        const char *path=getenv("AAP_HANDLER_FAULT_TSV");
        if(path && *path) {
            handler_fault_reference=fopen(path,"w");
            if(!handler_fault_reference) return 1;
            fputs("memory\touter\tinner\tvariant\tpc\tnext_pc\touter_link\tapr_link\tac1\tfirst_pi_ticks\tfault_ticks\tsecond_pi_ticks\tlogical_ticks\n",handler_fault_reference);
        }
    }
    handler_fault_probes();
    if(handler_fault_reference && (ferror(handler_fault_reference)||fclose(handler_fault_reference)!=0)) return 1;
    {
        const char *path=getenv("AAP_HANDLER_UUO_TSV");
        if(path && *path) {
            handler_uuo_reference=fopen(path,"w");
            if(!handler_uuo_reference) return 1;
            fputs("memory\tchannel\topcode\tpc\tnext_pc\tsaved_040\touter_link\tuuo_link\tpi_ticks\tuuo_ticks\tlogical_ticks\n",handler_uuo_reference);
        }
    }
    handler_uuo_probes();
    if(handler_uuo_reference && (ferror(handler_uuo_reference)||fclose(handler_uuo_reference)!=0)) return 1;
    historical_permission_probe();
    binary_tape_probes();
    binary_resume_probes();
    binary_stream_probes();
    binary_abort_probes();
    if (device_contention_reference && (ferror(device_contention_reference) || fclose(device_contention_reference) != 0)) return 1;
    if (permission_reference && (ferror(permission_reference) || fclose(permission_reference) != 0)) return 1;
    if (io_attached_trap_reference && (ferror(io_attached_trap_reference) || fclose(io_attached_trap_reference) != 0)) return 1;
    if (io_reference && (ferror(io_reference) || fclose(io_reference) != 0)) return 1;
    if (pi_block_reference && (ferror(pi_block_reference) || fclose(pi_block_reference) != 0)) return 1;
    if (pi_transfer_reference && (ferror(pi_transfer_reference) || fclose(pi_transfer_reference) != 0)) return 1;
    if (pi_device_reference && (ferror(pi_device_reference) || fclose(pi_device_reference) != 0)) return 1;
    if (pi_user_reference && (ferror(pi_user_reference) || fclose(pi_user_reference) != 0)) return 1;
    if (pi_sequence_reference && (ferror(pi_sequence_reference) || fclose(pi_sequence_reference) != 0))
        return 1;
    if (pi_reference && (ferror(pi_reference) || fclose(pi_reference) != 0))
        return 1;
    if (fault_reference && (ferror(fault_reference) || fclose(fault_reference) != 0))
        return 1;
    if (trap_reference && (ferror(trap_reference) || fclose(trap_reference) != 0))
        return 1;
    if (reference && (ferror(reference) || fclose(reference) != 0)) {
        fprintf(stderr, "reference export failed\n");
        return 1;
    }
    puts("AAP complete instruction reference probes: PASS");
    return 0;
}
