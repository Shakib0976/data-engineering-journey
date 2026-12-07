import csv
import os
from abc import ABC, abstractmethod

from robust_report import (
    PATH,
    OUTDIR,
    COLUMNS,
    BadRecordError,
    parse_row,
    write_rejected,
    print_summary,
    log,
)


class Extractor(ABC):
    def __init__(self, source):
        self.source = source
        self.rows_read = 0

    @abstractmethod
    def extract(self):
        """Return (line_no, row) pairs."""


class Transformer(ABC):
    def __init__(self):
        self.rejected = []

    @abstractmethod
    def transform(self, rows):
        """Return clean records."""


class Loader(ABC):
    def __init__(self, target):
        self.target = target
        self.rows_written = 0

    @abstractmethod
    def load(self, records):
        """Write records to a destination."""


class CsvExtractor(Extractor):
    def extract(self):
        with open(self.source, encoding="utf-8", newline="") as file:
            rows = list(csv.reader(file))

        data = list(enumerate(rows[1:], start=2))
        self.rows_read = len(data)
        return data


class WeekTransformer(Transformer):
    def __init__(self):
        super().__init__()
        self.seen_ids = set()

    def transform(self, rows):
        records = []

        for line_no, row in rows:
            try:
                rec = parse_row(row, self.seen_ids)
            except BadRecordError as err:
                self.rejected.append(
                    (line_no, type(err).__name__, str(err))
                )
                log.error(
                    "Line %d rejected - %s: %s",
                    line_no,
                    type(err).__name__,
                    err,
                )
            else:
                records.append(rec)
                self.seen_ids.add(rec["order_id"])

        return records


class CsvLoader(Loader):
    def load(self, records):
        with open(self.target, "w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=COLUMNS)
            writer.writeheader()
            writer.writerows(records)

        self.rows_written = len(records)


class RejectLoader(Loader):
    def load(self, records):
        write_rejected(records)
        self.rows_written = len(records)


class Pipeline:
    def __init__(self, extractor, transformer, loaders, reject_loader):
        self.extractor = extractor
        self.transformer = transformer
        self.loaders = loaders
        self.reject_loader = reject_loader

    def run(self):
        rows = self.extractor.extract()
        records = self.transformer.transform(rows)

        for loader in self.loaders:
            loader.load(records)

        self.reject_loader.load(self.transformer.rejected)
        return records


def main():
    pipeline = Pipeline(
        extractor=CsvExtractor(PATH),
        transformer=WeekTransformer(),
        loaders=[
            CsvLoader(
                os.path.join(OUTDIR, "orders_week3_clean.csv")
            )
        ],
        reject_loader=RejectLoader(
            os.path.join(OUTDIR, "rejected.csv")
        ),
    )

    records = pipeline.run()

    print_summary(
        pipeline.extractor.rows_read,
        records,
        pipeline.transformer.rejected,
    )


if __name__ == "__main__":
    main()