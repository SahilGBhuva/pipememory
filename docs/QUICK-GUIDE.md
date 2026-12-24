# PIPEMEMORY quick guide

A one-page walkthrough for a lab worker using the Custom investigation with real pipe and lab results. Forecasts and plans are simulated model output, not measurements. Decision support only.

1. Open PIPEMEMORY in your browser. Ask your lab lead for the address if you do not have it.
2. Choose **Use my own data** on the first screen.
3. Press **Load an example** to try the full flow with placeholder values, or type your own pipe size, flush rows and lab results. Use the links in **How to start** to jump to each part.
4. Read **What to focus on** and **Forecast day**. Tick **I confirm the sampling and flushing history** when the rows are complete and in time order.
5. Press **Run analysis**, or press Enter in a field. Read the answer box: the forecast range in µg/L and the next test to run. Treat any forecast marked **model mismatch** with caution.
6. Press **Save case**, enter a file name and press **Save file**. Keep the saved `.json` file: it holds the inputs, results and build.
7. Press **Report** to open the one-page report. Print it or save it as a PDF from your browser's print dialog.
8. Press **Open case** and choose a saved `.json` file. Check the note above the answer box (for example, **Case opened: case-a.json**) and the rerun forecast.
9. Press **Compare**, choose **Case A file** and **Case B file**, then press **Compare**. Read the comparison page: rows marked **Differs** changed between the cases, and the top line states the difference.
10. Type `9` in **Inner radius** to see a refusal. See the field turn red, **Run analysis** disable, and the message give the accepted range (0.3–3 cm). Open a damaged file to see the refusal note near the top of chapter 01.

| Form | Answer |
|:---:|:---:|
| ![Custom form: pipe inputs and short option labels](images/quick-guide-form.png) | ![Answer box with forecast range and next test](images/quick-guide-answer.png) |
| **Report** | **Comparison** |
| ![One-page lab report](images/quick-guide-report.png) | ![Two saved cases side by side](images/quick-guide-compare.png) |
