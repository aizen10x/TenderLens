
import { useState } from 'react';
import type { USP1AnalysisResult } from '../types';
import { analyzeBids } from '../services/analysisApi';

type UploadPageProps = {
  onResult: (result: USP1AnalysisResult) => void;
};

type ExtractedItem = {
  item: string;
  quantity: number;
  unit: string;
  rate: number;
  total: number;
};

const acceptedTypes = ['.xlsx', '.xls', '.csv'];

function isSupported(file: File) {
  const extension = `.${file.name.split('.').pop()?.toLowerCase()}`;
  return acceptedTypes.includes(extension);
}

function getVendorName(file: File) {
  return file.name.replace(/\.[^/.]+$/, '').trim();
}

function formatSize(bytes: number) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

// Normalize item names for duplicate detection.
function normalizeItemName(item: string) {
  return item.trim().replace(/\s+/g, ' ').toLowerCase();
}

// Parse common WhatsApp, email and manually typed quotation formats.
// Supported examples:
// Cement 200 bags @ 380
// Cement - 200 bags - Rs. 380
// Cement 200 bags at ₹380
// Cement 200 bags x 380
// 200 bags Cement @ 380
// Cement | 200 | bags | 380
function parsePastedQuotation(text: string) {
  const items: ExtractedItem[] = [];
  const errors: string[] = [];
  const lines = text.split(/\r?\n/).map((line) => line.trim()).filter(Boolean);
  const seenItems = new Map<string, number>();

  const cleanNumber = (value: string) =>
    Number(value.replace(/[₹,\s]/g, '').replace(/^(?:rs\.?|inr)/i, ''));

  const isMetadataLine = (line: string) => {
    const normalized = line.toLowerCase().replace(/[.!,:;]+$/g, '').trim();
    return (
      /^(hi|hello|dear|sir|madam|thanks|thank you|regards|best regards|quotation|quote|price list|vendor quotation|material quotation|item details|items|as discussed|please find|below are|total|grand total|subtotal|gst|tax|delivery|validity|terms and conditions)\b/i.test(normalized) ||
      /^(vendor|supplier|company|name|date|phone|mobile|address)\s*[:=-]/i.test(normalized) ||
      /^\+?\d[\d\s()-]{7,}$/.test(normalized)
    );
  };

  const parseLine = (line: string): Omit<ExtractedItem, 'total'> | null => {
    const number = String.raw`(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?`;
    const currency = String.raw`(?:₹\s*|rs\.?\s*|inr\s*)?`;
    const unit = String.raw`([a-zA-Z][a-zA-Z\s./]*?)`;

    // Delimited spreadsheet-like text: Item | Quantity | Unit | Rate
    const columns = line.split(/[|\t;]/).map((part) => part.trim()).filter(Boolean);
    if (columns.length >= 4) {
      const quantity = cleanNumber(columns[1]);
      const rate = cleanNumber(columns[3]);
      if (columns[0] && Number.isFinite(quantity) && Number.isFinite(rate)) {
        return { item: columns[0], quantity, unit: columns[2], rate };
      }
    }

    // Item first: Item 200 bags @ 380 / at ₹380 / x 380 / rate: 380
    const itemFirstPatterns = [
      new RegExp(String.raw`^(.+?)\s*[-:]?\s+(${number})\s+${unit}\s*(?:@|at\b|x\b|×|rate\s*[:=])\s*${currency}(${number})(?:\s*\/\s*[a-zA-Z]+)?$`, 'i'),
      new RegExp(String.raw`^(.+?)\s*[-:]?\s+(${number})\s+${unit}\s+${currency}(${number})$`, 'i'),
    ];

    for (const pattern of itemFirstPatterns) {
      const match = line.match(pattern);
      if (match) {
        return {
          item: match[1].replace(/[\s-]+$/, '').trim(),
          quantity: cleanNumber(match[2]),
          unit: match[3].trim(),
          rate: cleanNumber(match[4]),
        };
      }
    }

    // Quantity first: 200 bags Cement @ 380
    const quantityFirst = line.match(
      new RegExp(String.raw`^(${number})\s+${unit}\s+(.+?)\s*(?:@|at\b|x\b|×|rate\s*[:=])\s*${currency}(${number})$`, 'i')
    );
    if (quantityFirst) {
      return {
        item: quantityFirst[3].trim(),
        quantity: cleanNumber(quantityFirst[1]),
        unit: quantityFirst[2].trim(),
        rate: cleanNumber(quantityFirst[4]),
      };
    }

    // Hyphen-separated: Cement - 200 bags - Rs. 380
    const hyphenated = line.match(
      new RegExp(String.raw`^(.+?)\s+-\s+(${number})\s+${unit}\s+-\s+${currency}(${number})$`, 'i')
    );
    if (hyphenated) {
      return {
        item: hyphenated[1].trim(),
        quantity: cleanNumber(hyphenated[2]),
        unit: hyphenated[3].trim(),
        rate: cleanNumber(hyphenated[4]),
      };
    }

    return null;
  };

  for (const [index, line] of lines.entries()) {
    if (isMetadataLine(line)) continue;

    const parsed = parseLine(line);
    if (!parsed) {
      // Plain narrative lines are ignored; lines containing numbers are likely
      // intended quotation rows and should be corrected rather than silently lost.
      if (/\d/.test(line)) errors.push(`Could not extract item, quantity, unit and rate from line ${index + 1}: ${line}`);
      continue;
    }

    if (!parsed.item || !parsed.unit) {
      errors.push(`Missing item name or unit on line ${index + 1}: ${line}`);
      continue;
    }
    if (!Number.isFinite(parsed.quantity) || parsed.quantity <= 0) {
      errors.push(`Quantity must be greater than zero on line ${index + 1}: ${line}`);
      continue;
    }
    if (!Number.isFinite(parsed.rate) || parsed.rate <= 0) {
      errors.push(`Rate must be greater than zero on line ${index + 1}: ${line}`);
      continue;
    }

    const normalizedName = normalizeItemName(parsed.item);
    if (seenItems.has(normalizedName)) {
      errors.push(`Duplicate item detected: ${parsed.item} (lines ${seenItems.get(normalizedName)} and ${index + 1}). Please review the duplicate entries.`);
    } else {
      seenItems.set(normalizedName, index + 1);
    }

    items.push({
      ...parsed,
      total: Number((parsed.quantity * parsed.rate).toFixed(2)),
    });
  }

  if (items.length === 0 && errors.length === 0) {
    errors.push('No quotation rows were recognized. Use formats such as "Cement 200 bags @ 380" or "Cement - 200 bags - Rs. 380".');
  }

  return { items, errors };
}

// Convert extracted WhatsApp items into a CSV File.
function createWhatsAppQuotationFile(items: ExtractedItem[]) {
  const headers = ['Item', 'Quantity', 'Unit', 'Rate', 'Total'];

  const escapeCsv = (value: string | number) => {
    const text = String(value);
    return `"${text.replace(/"/g, '""')}"`;
  };

  const rows = items.map((item) =>
    [
      item.item,
      item.quantity,
      item.unit,
      item.rate,
      item.total,
    ]
      .map(escapeCsv)
      .join(',')
  );

  const csvContent = [
    headers.join(','),
    ...rows,
  ].join('\n');

  return new File(
    ['\uFEFF', csvContent],
    'WhatsApp_Quotation.csv',
    { type: 'text/csv' }
  );
}

export default function UploadPage({ onResult }: UploadPageProps) {
  const [boq, setBoq] = useState<File | null>(null);
  const [specification, setSpecification] = useState<File | null>(null);
  const [quotations, setQuotations] = useState<File[]>([]);
  const [pastedText, setPastedText] = useState('');

  const [message, setMessage] = useState('');
  const [messageType, setMessageType] = useState<'success' | 'error' | 'info'>('info');
  const [loading, setLoading] = useState(false);

  const [extractedItems, setExtractedItems] = useState<ExtractedItem[]>([]);
  const [extractionErrors, setExtractionErrors] = useState<string[]>([]);
  const [hasExtracted, setHasExtracted] = useState(false);

  function validateFile(file: File) {
    if (!isSupported(file)) {
      setMessage(
        `Unsupported format: ${file.name}. USP1 currently supports CSV, XLSX and XLS files only.`
      );
      setMessageType('error');
      return false;
    }

    return true;
  }

  function addQuotations(files: FileList | null) {
    if (!files) return;

    const selected = Array.from(files);
    const valid = selected.filter(isSupported);

    setQuotations((previous) => [...previous, ...valid]);

    if (valid.length !== selected.length) {
      setMessage('Some files were skipped. Only CSV, XLSX and XLS are supported.');
      setMessageType('error');
    } else if (valid.length > 0) {
      setMessage(`${valid.length} quotation file(s) added.`);
      setMessageType('success');
    }
  }

  function previewPastedQuotation() {
    if (!pastedText.trim()) {
      setExtractedItems([]);
      setExtractionErrors([]);
      setHasExtracted(false);
      setMessage('Please paste quotation text first.');
      setMessageType('error');
      return;
    }

    const result = parsePastedQuotation(pastedText);

    setExtractedItems(result.items);
    setExtractionErrors(result.errors);
    setHasExtracted(true);

    if (result.items.length > 0 && result.errors.length === 0) {
      setMessage(`${result.items.length} quotation item(s) extracted successfully.`);
      setMessageType('success');
    } else if (result.items.length > 0) {
      setMessage('Some lines need correction before analysis.');
      setMessageType('info');
    } else {
      setMessage('No valid quotation items found. Please check the format.');
      setMessageType('error');
    }
  }

  async function handleAnalyze() {
    setMessage('');

    if (!boq) {
      setMessage('Please select the original BOQ file.');
      setMessageType('error');
      return;
    }

    if (pastedText.trim() && !hasExtracted) {
      setMessage('Please click Extract Quotation Items before analysis.');
      setMessageType('error');
      return;
    }

    if (pastedText.trim() && extractionErrors.length > 0) {
      setMessage('Please correct all WhatsApp quotation lines, including duplicate items, before analysis.');
      setMessageType('error');
      return;
    }

    if (pastedText.trim() && extractedItems.length === 0) {
      setMessage('No valid WhatsApp quotation items found.');
      setMessageType('error');
      return;
    }

    const analysisFiles = [...quotations];
    const vendorNames = analysisFiles.map(getVendorName);

    // Add WhatsApp quotation as another vendor.
    if (extractedItems.length > 0) {
      const whatsappVendorName = 'WhatsApp_Quotation';

      if (vendorNames.includes(whatsappVendorName)) {
        setMessage(
          'A quotation with the name WhatsApp_Quotation already exists. Rename that file and try again.'
        );
        setMessageType('error');
        return;
      }

      const whatsappFile = createWhatsAppQuotationFile(extractedItems);

      analysisFiles.push(whatsappFile);
      vendorNames.push(whatsappVendorName);
    }

    if (analysisFiles.length === 0) {
      setMessage('Please upload a vendor quotation or provide WhatsApp quotation text.');
      setMessageType('error');
      return;
    }

    if (
      vendorNames.some((name) => !name) ||
      new Set(vendorNames).size !== vendorNames.length
    ) {
      setMessage('Vendor filenames must be unique and non-empty.');
      setMessageType('error');
      return;
    }

    setLoading(true);
    setMessage('Uploading files and analyzing vendor quotations...');
    setMessageType('info');

    try {
      const result = await analyzeBids(
        boq,
        analysisFiles,
        vendorNames,
        specification ?? undefined,
      );

      setMessage(
        `Analysis successful! ${result.vendor_count} vendor(s) analyzed.`
      );
      setMessageType('success');

      onResult(result);
    } catch (error) {
      setMessage(
        error instanceof Error
          ? error.message
          : 'Something went wrong during analysis.'
      );
      setMessageType('error');
    } finally {
      setLoading(false);
    }
  }

  function renderFile(file: File, remove: () => void) {
    return (
      <div
        key={`${file.name}-${file.lastModified}`}
        className="flex items-center justify-between gap-3 rounded-lg border border-gray-200 bg-white p-3"
      >
        <div className="min-w-0">
          <p className="truncate text-sm font-medium text-gray-800">
            {file.name}
          </p>
          <p className="text-xs text-gray-500">
            {formatSize(file.size)}
          </p>
        </div>

        <button
          type="button"
          disabled={loading}
          onClick={remove}
          className="shrink-0 rounded px-3 py-1 text-sm text-red-600 hover:bg-red-50 disabled:opacity-50"
        >
          Remove
        </button>
      </div>
    );
  }

  const extractedTotal = extractedItems.reduce(
    (sum, item) => sum + item.total,
    0
  );

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-gray-900">
          Upload Project Documents
        </h2>
        <p className="mt-1 text-sm text-gray-600">
          Upload your BOQ and vendor quotations to prepare your procurement analysis.
        </p>
      </div>

      {/* BOQ */}
      <section className="rounded-xl border border-gray-200 bg-white p-5">
        <h3 className="font-semibold text-gray-900">
          1. Original BOQ
        </h3>
        <p className="mb-3 text-sm text-gray-500">
          Upload the project's original Bill of Quantities.
        </p>

        <input
          type="file"
          accept=".xlsx,.xls,.csv"
          disabled={loading}
          onChange={(event) => {
            const file = event.target.files?.[0];

            if (file && validateFile(file)) {
              setBoq(file);
              setMessage('');
            }

            event.target.value = '';
          }}
          className="block w-full text-sm text-gray-600 file:mr-3 file:rounded-lg file:border-0 file:bg-blue-50 file:px-4 file:py-2 file:font-medium file:text-blue-700"
        />

        {boq && (
          <div className="mt-3">
            {renderFile(boq, () => setBoq(null))}
          </div>
        )}
      </section>

      {/* Technical specifications */}
      <section className="rounded-xl border border-gray-200 bg-white p-5">
        <h3 className="font-semibold text-gray-900">
          2. Technical Specifications
        </h3>
        <p className="mb-3 text-sm text-gray-500">
          Optional: Upload the project technical specification PDF. Its
          requirements will be used for USP2 vendor compliance analysis.
          Only text-based PDFs are supported; scanned/image-only PDFs need OCR
          and cannot currently be processed.
        </p>

        <input
          type="file"
          accept=".pdf,application/pdf"
          disabled={loading}
          onChange={(event) => {
            const file = event.target.files?.[0];

            if (file) {
              const isPdf = file.name.toLowerCase().endsWith('.pdf');
              const isWithinLimit = file.size <= 20 * 1024 * 1024;

              if (!isPdf) {
                setMessage('Please select a PDF technical specification file.');
                setMessageType('error');
              } else if (!isWithinLimit) {
                setMessage('Specification PDF must be 20 MB or smaller.');
                setMessageType('error');
              } else {
                setSpecification(file);
                setMessage('Technical specification PDF selected. It will be included in USP2 analysis.');
                setMessageType('success');
              }
            }

            event.target.value = '';
          }}
          className="block w-full text-sm text-gray-600 file:mr-3 file:rounded-lg file:border-0 file:bg-blue-50 file:px-4 file:py-2 file:font-medium file:text-blue-700"
        />

        {specification && (
          <div className="mt-3">
            {renderFile(specification, () => setSpecification(null))}
          </div>
        )}
      </section>

      {/* Vendor quotations */}
      <section className="rounded-xl border border-gray-200 bg-white p-5">
        <h3 className="font-semibold text-gray-900">
          3. Vendor Quotations
        </h3>
        <p className="mb-3 text-sm text-gray-500">
          Upload one or more vendor quotations. Supported formats: CSV, XLSX and XLS.
          Vendor names are taken from filenames.
        </p>

        <input
          type="file"
          multiple
          accept=".xlsx,.xls,.csv"
          disabled={loading}
          onChange={(event) => {
            addQuotations(event.target.files);
            event.target.value = '';
          }}
          className="block w-full text-sm text-gray-600 file:mr-3 file:rounded-lg file:border-0 file:bg-blue-50 file:px-4 file:py-2 file:font-medium file:text-blue-700"
        />

        <div className="mt-3 space-y-2">
          {quotations.map((file, index) => (
            <div key={`${file.name}-${file.lastModified}-${index}`}>
              {renderFile(file, () =>
                setQuotations((previous) =>
                  previous.filter((_, i) => i !== index)
                )
              )}
            </div>
          ))}
        </div>

        <p className="mt-3 text-xs text-gray-500">
          {quotations.length} quotation file(s) selected.
        </p>
      </section>

      {/* WhatsApp / Pasted quotation */}
      <section className="rounded-xl border border-gray-200 bg-white p-5">
        <h3 className="font-semibold text-gray-900">
          4. WhatsApp / Pasted Quotation
        </h3>
        <p className="mb-3 text-sm text-gray-500">
          Paste quotation messages received through WhatsApp, email or other sources.
        </p>

        <textarea
          value={pastedText}
          disabled={loading}
          onChange={(event) => {
            setPastedText(event.target.value);
            setExtractedItems([]);
            setExtractionErrors([]);
            setHasExtracted(false);
          }}
          rows={5}
          placeholder={'Example:\nCement 200 bags @ 380\nSteel 1000 KG @ 62\nSand 50 tons @ 1800'}
          className="w-full rounded-lg border border-gray-300 p-3 text-sm outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
        />

        <p className="mt-1 text-xs text-gray-500">
          {pastedText.length} characters
        </p>

        <button
          type="button"
          onClick={previewPastedQuotation}
          disabled={!pastedText.trim() || loading}
          className="mt-3 rounded-lg bg-blue-700 px-4 py-2 text-sm font-medium text-white hover:bg-blue-800 disabled:cursor-not-allowed disabled:opacity-50"
        >
          Extract Quotation Items
        </button>

        {/* Extraction preview */}
        {extractedItems.length > 0 && (
          <div className="mt-5">
            <h4 className="mb-3 font-semibold text-gray-900">
              Extraction Preview
            </h4>

            <div className="overflow-x-auto rounded-lg border border-gray-200">
              <table className="w-full text-left text-sm">
                <thead className="bg-gray-50">
                  <tr>
                    <th className="p-3">Item</th>
                    <th className="p-3">Quantity</th>
                    <th className="p-3">Unit</th>
                    <th className="p-3">Rate</th>
                    <th className="p-3">Total</th>
                  </tr>
                </thead>

                <tbody>
                  {extractedItems.map((item, index) => (
                    <tr key={`${item.item}-${index}`} className="border-t">
                      <td className="p-3 font-medium">{item.item}</td>
                      <td className="p-3">{item.quantity}</td>
                      <td className="p-3">{item.unit}</td>
                      <td className="p-3">
                        ₹{item.rate.toLocaleString('en-IN')}
                      </td>
                      <td className="p-3">
                        ₹{item.total.toLocaleString('en-IN')}
                      </td>
                    </tr>
                  ))}
                </tbody>

                <tfoot className="border-t bg-gray-50 font-semibold">
                  <tr>
                    <td colSpan={4} className="p-3 text-right">
                      Extracted Total
                    </td>
                    <td className="p-3">
                      ₹{extractedTotal.toLocaleString('en-IN')}
                    </td>
                  </tr>
                </tfoot>
              </table>
            </div>
          </div>
        )}

        {/* Extraction errors */}
        {extractionErrors.length > 0 && (
          <div className="mt-4 rounded-lg border border-yellow-200 bg-yellow-50 p-3 text-sm text-yellow-800">
            <p className="font-semibold">Lines needing correction</p>
            <ul className="mt-2 list-disc space-y-1 pl-5">
              {extractionErrors.map((error, index) => (
                <li key={index}>{error}</li>
              ))}
            </ul>
          </div>
        )}

        {hasExtracted && extractedItems.length > 0 && extractionErrors.length === 0 && (
          <p className="mt-3 text-sm font-medium text-green-700">
            WhatsApp quotation is ready. It will be submitted as an additional vendor during analysis.
          </p>
        )}

        <p className="mt-3 text-xs text-gray-500">
          Extracted WhatsApp items are converted into a CSV quotation and sent to the USP1 backend.
          PDF and image OCR are still pending.
        </p>
      </section>

      {/* Feedback */}
      {message && (
        <div
          role="status"
          className={`rounded-lg p-3 text-sm ${
            messageType === 'error'
              ? 'bg-red-50 text-red-700'
              : messageType === 'success'
                ? 'bg-green-50 text-green-700'
                : 'bg-blue-50 text-blue-700'
          }`}
        >
          {message}
        </div>
      )}

      {/* Actions */}
      <div className="flex flex-wrap gap-3">
        <button
          type="button"
          disabled={loading}
          onClick={handleAnalyze}
          className="rounded-lg bg-blue-700 px-5 py-3 font-medium text-white hover:bg-blue-800 disabled:cursor-not-allowed disabled:opacity-60"
        >
          {loading ? 'Analyzing...' : 'Analyze Vendor Bids'}
        </button>
      </div>

      <p className="text-xs text-gray-500">
        BOQ and vendor quotations are analyzed through USP1. An optional
        text-based technical specification PDF is sent for USP2 compliance
        analysis. Scanned PDF/image OCR is not supported yet. WhatsApp text is
        converted into a quotation file before submission.
      </p>
    </div>
  );
}
