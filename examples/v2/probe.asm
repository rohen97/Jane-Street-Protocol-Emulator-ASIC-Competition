# Four tries. Deselect for 600 ns, select, allow 8 observations of A3.
        LIMIT 4
        DRIVE 3 3 30
        DRIVE 3 2 1
        RETRY 8 8 8
        MARK 1
        DRIVE 3 3 30
        STOP
