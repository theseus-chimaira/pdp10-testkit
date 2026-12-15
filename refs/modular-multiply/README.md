# Modular multiplication regression witnesses

Run ./run-misc-tests.sh run-id native-modular-multiply --manual with
a matched compiler/runtime prefix. The original 459-check shift/add
fixture remains in the compiler matrix and is reused. The distinct
612-check shift/subtract fixture was recovered byte-identically from
historical report artifacts; see provenance.json for both identities.
The original operand tables and independent expected products are
unchanged. Both original lowering patterns must be reached somewhere
in their corresponding profile sets. The historical comparison
reports remain evidence, not current timing qualification.

The related native-narrow-slot suite compiles the existing
gcc-stack-narrow-array-v1.c and extracts its three address functions
using the original replay boundary. It uses the existing typed-wrap
oracle for 720 raw-pointer cases per profile, including the original
expanded signed count domain. The full C fixture remains in the
matrix. Current positive checks do not replace the historical
negative controls against old defective compiler revisions.
