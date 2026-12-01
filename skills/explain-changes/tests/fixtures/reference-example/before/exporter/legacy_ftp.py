"""Backup upload to the old FTP server."""
import ftplib
import io


def upload_backup(report):
    """Upload the report to the backup FTP server."""
    with ftplib.FTP("backup.example.com") as ftp:
        ftp.login()
        ftp.storbinary("STOR report.txt", io.BytesIO(str(report).encode("utf-8")))
