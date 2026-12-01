/* All nine trigraphs, before splicing and before token recognition. */
??=define JOIN(a,b) a ??=??= b
??=define NUMBER 4 ??/
+ 5
static int JOIN(Val,ue) = NUMBER;
static char overlap[] = "????=??x?";
static char nosynth[] = "?\
?=";
static char nosynth2[] = "??\
=";
static char two_slashes[] = "a\\
n";
static char tri_slashes[] = "a??/??/
n";
static char escape[] = "??/n";
static char punctuation[] = "??=??(??)??'??<??!??>??-";
??=line 100
static int physical_line = __LINE__ ??/
+ 0;
static int following_line = __LINE__;
// The next physical line is still a comment. ??/
this is not C code
int main(void) ??<
    int a??(2??) = ??< 2, 3 ??>;
    int x = (1 ??! 2) ??' 1;
    if (Value != 9 ??!??! x != 2 ??!??! (??-0) != -1) return 1;
    if (overlap[0]!='?' || overlap[1]!='?' || overlap[2]!='#' ||
        overlap[3]!='?' || overlap[4]!='?' || overlap[5]!='x' ||
        overlap[6]!='?' || overlap[7]!=0) return 2;
    if (nosynth[0]!='?' || nosynth[1]!='?' || nosynth[2]!='=' ||
        nosynth[3]!=0 || nosynth2[0]!='?' || nosynth2[1]!='?' ||
        nosynth2[2]!='=' || nosynth2[3]!=0) return 3;
    if (two_slashes[0]!='a' || two_slashes[1]!='\n' || two_slashes[2]!=0 ||
        tri_slashes[0]!='a' || tri_slashes[1]!='\n' || tri_slashes[2]!=0 ||
        escape[0]!='\n' || escape[1]!=0) return 4;
    if (punctuation[0]!='#' || punctuation[1]!='[' || punctuation[2]!=']' ||
        punctuation[3]!='^' || punctuation[4]!='{' || punctuation[5]!='|' ||
        punctuation[6]!='}' || punctuation[7]!='~' || punctuation[8]!=0) return 5;
    if (physical_line!=100 || following_line!=102 || a??(1??)!=3) return 6;
    return 0;
??>
