// Built-in Field example data for teaching only. Local only, no dependency.
// The 40 rows are made up: flush days close together at the start and then
// spread out, one stagnation time (72 h), and one detection limit (0.5 µg/L)
// the data supports with results above and below it.
export const EXAMPLE_NAME = "Example data (40 made-up rows)";
export const EXAMPLE_LINE = "This is example data. It is not your own data.";
export const EXAMPLE_BUTTON_TEXT = "TRY AN EXAMPLE";
export const EXAMPLE_OWN_TEXT = "LOAD YOUR OWN FILE";
export const EXAMPLE_FORECAST_DAY = 300;
export const EXAMPLE_SAVE_REASON = "Save case is off while example data is loaded.";
export const EXAMPLE_PACK_REASON = "Save report pack is off while example data is loaded.";
export const EXAMPLE_LOAD_TOAST = "Example data loaded: 40 made-up rows.";
export const EXAMPLE_XLSX_TEXT = "MAKE A SHEET FROM THE EXAMPLE";
export const EXAMPLE_XLSX_NAME = "pipememory-example.xlsx";
export const EXAMPLE_XLSX_SHEET = "Example data";

export const EXAMPLE_CSV = `# Built-in example data for teaching only. Made up, not real measurements.
# 40 rows: flush days close together at the start, then spread out; one stagnation (72 h); detection limit 0.5 ug/L.
day,stagnation_hours,value,detection_limit
0,72,13.23,0.5
3,72,8.75,0.5
6,72,7.37,0.5
9,72,4.96,0.5
12,72,3.98,0.5
15,72,3.1,0.5
18,72,2.69,0.5
21,72,2.4,0.5
24,72,2.29,0.5
27,72,1.48,0.5
30,72,1.52,0.5
33,72,1.51,0.5
37,72,1.4,0.5
41,72,1.56,0.5
45,72,1.05,0.5
49,72,1.23,0.5
53,72,0.89,0.5
57,72,0.93,0.5
61,72,0.89,0.5
65,72,0.74,0.5
70,72,0.57,0.5
75,72,0.77,0.5
80,72,0.57,0.5
85,72,0.62,0.5
90,72,<0.5,0.5
96,72,<0.5,0.5
102,72,<0.5,0.5
108,72,<0.5,0.5
114,72,<0.5,0.5
120,72,<0.5,0.5
128,72,<0.5,0.5
136,72,<0.5,0.5
144,72,<0.5,0.5
152,72,<0.5,0.5
160,72,<0.5,0.5
170,72,<0.5,0.5
180,72,<0.5,0.5
190,72,<0.5,0.5
200,72,<0.5,0.5
214,72,<0.5,0.5
`;
