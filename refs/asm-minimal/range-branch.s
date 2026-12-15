.text
.globl probe
probe:
caml 1,[-0d16]
jumpl 1,yes
setz 1,
popj 17,
yes: movei 1,1
popj 17,
