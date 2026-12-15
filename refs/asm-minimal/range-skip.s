.text
.globl probe
probe:
        ash     1,-0d4
        aose    0,1
         tdza   1,1
        movei   1,1
        popj    17,
