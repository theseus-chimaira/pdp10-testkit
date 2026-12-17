// Exercise the real APR CPA latch at its decoded I/O pulse boundary.
// This is a signal-level test, not guest execution or physical timing.
module pdp6_apr_permission_test;
    reg clk = 0;
    always #10 clk = ~clk;
    reg reset = 1;
    reg master_start = 0, io_reset = 0, cono = 0, status = 0;
    reg restore = 0, user_mode = 0, restore_permission = 0;
    reg [3:9] device = 0;
    reg [0:35] bus_word = 0;
    wire [0:35] bus_out;
    integer errors = 0, cases = 0, file_handle, rc;
    integer initial_permission, expected_permission;
    reg [0:35] mask;
    string fixture;

    apr dut(.clk(clk), .reset(reset), .sw_power(1'b1),
        .key_start(1'b0), .key_read_in(1'b0), .key_mem_cont(1'b0),
        .key_inst_cont(1'b0), .key_mem_stop(1'b0), .key_inst_stop(1'b0),
        .key_exec(1'b0), .key_io_reset(1'b0), .key_dep(1'b0),
        .key_dep_nxt(1'b0), .key_ex(1'b0), .key_ex_nxt(1'b0),
        .sw_addr_stop(1'b0), .sw_mem_disable(1'b0), .sw_repeat(1'b0),
        .datasw(36'b0), .mas(18'b0), .sw_rim_maint(1'b0),
        .sw_repeat_bypass(1'b0), .sw_art3_maint(1'b0),
        .sw_sct_maint(1'b0), .sw_split_cyc(1'b0),
        .membus_addr_ack(1'b0), .membus_rd_rs(1'b0), .membus_mb_in(36'b0),
        .iobus_pi_req(7'b0), .iobus_iob_in(bus_word),
        .iobus_dr_split(1'b0), .iobus_rdi_data(1'b0),
        .iobus_iob_out(bus_out));

    task tick;
        begin
            @(posedge clk); #1;
        end
    endtask

    task check_permission(input bit expected, input string label_text);
        begin
            // Status is read through the real CPA bus mux, not a copy
            // of the permission logic in the testbench.
            status = 1;
            #1;
            cases = cases + 1;
            if (dut.cpa_iot_user !== expected || bus_out[20] !== expected ||
                bus_out[21] !== user_mode) begin
                errors = errors + 1;
                $display("FAIL %s expected=%b latch=%b status=%b user=%b",
                    label_text, expected, dut.cpa_iot_user, bus_out[20], bus_out[21]);
            end else $display("PASS %s", label_text);
            status = 0;
        end
    endtask

    task restore_exec(input bit value);
        begin
            user_mode = 0;
            restore_permission = value;
            restore = 1;
            tick;
            restore = 0;
        end
    endtask

    initial begin
        if (!$value$plusargs("fixture=%s", fixture)) $fatal(1, "missing fixture");
        file_handle = $fopen(fixture, "r");
        if (!file_handle) $fatal(1, "cannot open fixture");
        // Supply already decoded pulses; keep unrelated CPU activity out
        // of this local CPA test. Never force the permission latch itself.
        force dut.mr_start = master_start;
        force dut.iobus_iob_reset = io_reset;
        force dut.iobus_ios = device;
        force dut.iobus_cono_set = cono;
        force dut.iobus_iob_fm_status = status;
        force dut.iob_fm_ar1 = 1'b0;
        force dut.ar_flag_set = restore;
        force dut.ex_user = user_mode;
        force dut.mb[6] = restore_permission;
        repeat (4) tick;
        reset = 0;
        master_start = 1;
        tick;
        master_start = 0;
        check_permission(0, "master-start");
        while (!$feof(file_handle)) begin
            rc = $fscanf(file_handle, "%d %o %d\n", initial_permission, mask, expected_permission);
            if (rc == 3) begin
                restore_exec(initial_permission != 0);
                bus_word = mask;
                cono = 1;
                tick;
                cono = 0;
                check_permission(expected_permission != 0,
                    $sformatf("CONO %06o initial=%0d", mask, initial_permission));
            end else if (!$feof(file_handle)) $fatal(1, "bad fixture row");
        end
        $fclose(file_handle);
        restore_exec(1);
        check_permission(1, "executive restore grant");
        restore_exec(0);
        check_permission(0, "executive restore revoke");
        user_mode = 1;
        restore_permission = 1;
        restore = 1;
        tick;
        restore = 0;
        check_permission(0, "user restore cannot grant");
        restore_exec(1);
        user_mode = 1;
        restore_permission = 0;
        restore = 1;
        tick;
        restore = 0;
        check_permission(1, "user restore cannot revoke");
        user_mode = 0;
        device = 1;
        bus_word = 36'o040000;
        cono = 1;
        tick;
        cono = 0;
        device = 0;
        check_permission(1, "non-APR CONO ignored");
        io_reset = 1;
        tick;
        io_reset = 0;
        check_permission(0, "I/O reset clears");
        restore_exec(1);
        master_start = 1;
        tick;
        master_start = 0;
        check_permission(0, "master-start clears prior grant");
        $display("PDP6 CPA permission: %0d/%0d", cases-errors, cases);
        if (cases != 16 || errors != 0) $fatal(1, "permission regression");
        $finish;
    end
endmodule
