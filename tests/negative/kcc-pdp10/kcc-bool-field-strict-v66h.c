/* codegen-kcc-extra: "-Pc99" */
/* Strict C retains the one-bit Boolean field constraint. */
struct invalid { _Bool value:2; };
