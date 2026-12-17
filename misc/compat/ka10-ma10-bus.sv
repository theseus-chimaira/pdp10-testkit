// Standalone MA10 nominal bus contract, with the actual backing RAM.
// Time is counted at 50 MHz edges; not a physical calibration.
`timescale 1ns/1ns
module ka10_ma10_bus_test;
    reg clk=0;
    always #10 clk=~clk;
    reg reset=1, power=1, rq=0, rd=0, wr=0, wr_rs=0;
    reg [17:0] address=0;
    reg [0:35] write_bus=0;
    wire ack, rd_rs;
    wire [0:35] read_bus;
    wire [17:0] ma;
    wire mr,mw,waitrequest;
    wire [35:0] wd,rr;
    integer tick=0, cases=0;
    localparam [35:0] OLD=36'o123456701234, NEW=36'o765432107654;
    localparam [35:0] POISON=36'o333333333333;
    localparam [17:0] A=18'o1234, B=18'o2345;
    ka10_ma10 dut(.clk(clk),.reset(reset),.power(power),
        .request_cycle(rq),.read_request(rd),.write_request(wr),
        .address(address),.write_restart(wr_rs),.write_bus(write_bus),
        .address_ack(ack),.read_restart(rd_rs),.read_bus(read_bus),
        .m_address(ma),.m_read(mr),.m_write(mw),.m_writedata(wd),
        .m_readdata(rr),.m_waitrequest(waitrequest));
    memory_16k ram(.clk(clk),.reset(~reset),.s_address(ma),
        .s_write(mw),.s_read(mr),.s_writedata(wd),
        .s_readdata(rr),.s_waitrequest(waitrequest));
    task step;
        begin @(posedge clk); #1; tick=tick+1; end
    endtask
    task check(input bit ok,input string what);
        if(!ok) $fatal(1,"tick %0d: %s",tick,what);
    endtask
    task initialize;
        begin
            reset=1;power=1;rq=0;rd=0;wr=0;wr_rs=0;address=0;write_bus=0;
            repeat(3) step();reset=0;repeat(3) step();
            // Seed guest memory, not controller state.
            ram.ram.ram[A]=OLD;ram.ram.ram[B]=~OLD;
        end
    endtask
    // Present a second read before the first bank cycle is available.
    // Check release and pulse width on every edge, including the queued request.
    task cycle_pair(input bit read_first,input bit write_first,
                    input integer restart_edge,input integer queue_edge);
        integer i, release_edge, t5, commit_edge;
        begin
            initialize();
            t5=(write_first && restart_edge>29)?restart_edge:29;
            release_edge=t5+21;
            commit_edge=t5+13; // backing RAM write follows controller T6 by two edges
            rq=1;rd=read_first;wr=write_first;address=A;
            step();
            check(ma==A,"first address latched");
            for(i=0;i<release_edge;i=i+1) begin
                // Values following edge i, before the next consuming edge.
                check(ack== (i==9),"first ACK pulse");
                check(rd_rs==(read_first && i==27),"first read restart pulse");
                check(read_bus===((read_first && (i==26 || i==27))?OLD:36'b0),"first read data and release");
                check(ma==A,"busy bank retains accepted address");
                check(mw==(write_first && (i==t5+11 || i==t5+12)),"write strobe at T6");
                check(ram.ram.ram[A]===((write_first && i>=commit_edge)?NEW:OLD),"backing RAM commit/retention");
                check(ram.ram.ram[B]===~OLD,"queued address not modified");
                if(i==9) rq=0;
                if(i==queue_edge) begin rq=1;rd=1;wr=0;address=B;end
                wr_rs=write_first && (i+1==restart_edge);
                write_bus=(write_first && i+1==restart_edge+1)?NEW:POISON;
                step();
            end
            check(ma==B,"next request accepted at release edge");
            check(mr,"second RAM read initiated");
            for(i=0;i<50;i=i+1) begin
                check(ack==(i==9),"second ACK pulse");
                check(rd_rs==(i==27),"second read restart pulse");
                check(read_bus===((i==26 || i==27)?~OLD:36'b0),"second data and release");
                check(!mw,"no second write");
                check(ma==B,"second address retained");
                if(i==9)rq=0;
                step();
            end
            check(!dut.active && !mr && !mw && !ack && !rd_rs && read_bus==0,"idle after second cycle");
            check(ram.ram.ram[A]===(write_first?NEW:OLD),"final first word");
            check(ram.ram.ram[B]===~OLD,"final second word");
            cases=cases+1;
            $display("PASS rd=%0d wr=%0d restart=%0d queued=%0d release=%0d",read_first,write_first,restart_edge,queue_edge,release_edge);
        end
    endtask
    integer j;
    initial begin
        cycle_pair(1,0,0,10);
        cycle_pair(1,0,0,27);
        cycle_pair(1,0,0,49);
        cycle_pair(0,1,11,10);
        cycle_pair(0,1,28,10);
        cycle_pair(0,1,29,10);
        cycle_pair(0,1,30,10);
        cycle_pair(0,1,70,10);
        cycle_pair(1,1,29,10);
        cycle_pair(1,1,30,10);
        cycle_pair(1,1,49,27);
        cycle_pair(1,1,50,27);
        cycle_pair(1,1,51,27);
        cycle_pair(1,1,100,27);
        cycle_pair(1,1,200,27);
        initialize(); rq=1;rd=1;address=18'o040000;
        for(j=0;j<100;j=j+1) begin
            step();check(!dut.active && !ack && !rd_rs && !mr && !mw && read_bus==0,"unselected bank ignores request");
        end
        address=A;step();check(ma==A && mr,"valid bank after unselected request");
        rq=0;repeat(50)step();check(!dut.active && !mr && !mw,"valid bank completes");
        cases=cases+1;$display("PASS unselected bank and recovery");
        $display("MA10 bus: %0d/16 PASS",cases);$finish;
    end
endmodule
