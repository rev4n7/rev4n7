// Feeds a name, in ASCII and most significant bit first, to both 1011 detectors
// from github.com/rev4n7/seq-detector and dumps the waves the profile header is drawn from.
`timescale 1ns/1ns
module tb_header;
    parameter N = 6;
    reg [8*N-1:0] name = "rev4n7";

    reg clk = 0, areset = 1, in = 0;
    wire hit, hit_mealy;
    integer k = 0, hits = 0;

    seq_universal dut   (.clk(clk), .areset(areset), .in(in), .pattern(4'b1011), .out(hit));
    seqmealy      check (.clk(clk), .areset(areset), .in(in), .out(hit_mealy));

    always #5 clk = ~clk;

    always @(posedge clk)
        if (!areset && k < 8*N) begin
            in <= name[8*N-1-k];
            k  <= k + 1;
        end
        else in <= 0;

    always @(negedge clk) begin
        if (hit !== hit_mealy) $display("MISMATCH at %0t", $time);
        if (hit) begin
            hits = hits + 1;
            $display("hit %0d on bit %0d, letter %0d of the name", hits, k - 1, (k - 1) / 8 + 1);
        end
    end

    initial begin
        $dumpfile("header.vcd");
        $dumpvars(0, tb_header);
        #12 areset = 0;
        wait (k == 8*N);
        repeat (3) @(posedge clk);
        $display("%0d hits in %0d bits", hits, 8*N);
        $finish;
    end
endmodule
