-- Test only. Link with the pinned external OHWR controller in a temporary library.
library ieee;
use ieee.std_logic_1164.all;
use ieee.numeric_std.all;
use std.textio.all;
entity reference is end;
architecture test of reference is
    signal clk : std_logic := '0';
    signal rst : std_logic := '1';
    signal busy : std_logic;
    signal load, locks : std_logic_vector(3 downto 0) := (others => '0');
    signal code, value : std_logic_vector(9 downto 0);
begin
    clk <= not clk after 4 ns;
    device: entity work.DelayController(syn)
        generic map (125000000)
        port map(clk,rst,code,load(0),code,load(1),code,load(2),code,load(3),
                 value,locks(0),locks(1),locks(2),locks(3),busy);
    process
        file vectors: text open read_mode is "vectors.txt";
        variable row: line;
        variable number: integer;
    begin
        wait until falling_edge(clk);
        rst <= '0';
        while not endfile(vectors) loop
            readline(vectors,row);
            for i in 0 to 3 loop
                read(row,number);
                code <= std_logic_vector(to_unsigned(number,10));
                load(i) <= '1';
                wait until falling_edge(clk);
                assert busy='1' severity failure;
                report "BUS " & integer'image(to_integer(unsigned(locks & value)));
                load(i) <= '0';
                wait until falling_edge(clk);
                assert busy='0' and locks="1111" and value=code severity failure;
            end loop;
        end loop;
        std.env.finish;
    end process;
end;
