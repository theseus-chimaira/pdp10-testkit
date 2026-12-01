/* codegen-kcc-extra: "-Pgnu99" */
/* GNU/KCC extension cannot exceed the declared Boolean storage width. */
struct invalid { _Bool value:10; };
