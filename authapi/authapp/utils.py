from rest_framework.response import Response
from rest_framework import status as http_status
from django.conf import settings
from django.utils import timezone
from django.template.loader import render_to_string
from datetime import timedelta
from .models import UserReports, UserJobs
import os
import uuid


def build_response(
    message="No message found",
    status=False,
    status_code=500,
    response=None,
    http_status_code=http_status.HTTP_500_INTERNAL_SERVER_ERROR,
):
    return Response(
        {
            "message": message,
            "status": status,
            "status_code": status_code,
            "response": response,
        },
        status=http_status_code,
    )


def generate_reference(user_id, uploaded_file):
    if not user_id or not uploaded_file:
        return None

    user_folder_name = f"user_{user_id}"
    folder_path = os.path.join(settings.MEDIA_ROOT, user_folder_name)
    os.makedirs(folder_path, exist_ok=True)

    file_name = f"cv_{uuid.uuid4()}.pdf"
    file_path = os.path.join(folder_path, file_name)

    # Write file to disk
    with open(file_path, "wb+") as destination:
        for chunk in uploaded_file.chunks():
            destination.write(chunk)

    return os.path.join(user_folder_name, file_name)  # relative path for reference

# utils.py

def generate_report_html(frequency, start_date, now, total_jobs, total_easy, percent_easy, applied_easy, percent_applied, non_easy_apply_jobs):
    non_easy_html = ""
    for job in non_easy_apply_jobs:
        non_easy_html += f"""
            <li style="margin-bottom: 10px;">
                <strong>{job.job_title}</strong> at <em>{job.company_name}</em><br>
                <a href="{job.job_url}" style="color: #0056b3; text-decoration: none;" target="_blank">{job.job_url}</a>
            </li>
        """

    return f"""
    <html>
    <head>
        <meta charset="UTF-8">
        <title>Job Application Report</title>
    </head>
    <body style="margin: 0; padding: 0; background-color: #f2f4f8; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;">
        <div style="max-width: 650px; margin: 40px auto; background: #ffffff; border-radius: 10px; overflow: hidden; box-shadow: 0 10px 30px rgba(0, 0, 0, 0.08);">
            <div style="background-color: #0056b3; color: white; padding: 30px 20px;">
                <h2 style="margin: 0; font-size: 22px; text-align: center;">📊 Job Application Report ({frequency.capitalize()})</h2>
            </div>

            <div style="padding: 30px 40px;">
                <p style="font-size: 15px; color: #444; text-align: center; margin-bottom: 30px;">
                    <strong>Time Range:</strong><br>
                    <span style="color: #222;">{start_date.strftime('%Y-%m-%d %H:%M')}</span> to
                    <span style="color: #222;">{now.strftime('%Y-%m-%d %H:%M')}</span>
                </p>

                <table style="width: 100%; border-collapse: collapse; font-size: 16px;">
                    <thead>
                        <tr style="background-color: #eef2f7;">
                            <th style="text-align: left; padding: 12px; border-bottom: 2px solid #ccc;">Metric</th>
                            <th style="text-align: right; padding: 12px; border-bottom: 2px solid #ccc;">Value</th>
                        </tr>
                    </thead>
                    <tbody>
                        <tr>
                            <td style="padding: 12px; border-top: 1px solid #eee;">Total Jobs</td>
                            <td style="padding: 12px; border-top: 1px solid #eee; text-align: right;"><strong>{total_jobs}</strong></td>
                        </tr>
                        <tr>
                            <td style="padding: 12px; border-top: 1px solid #eee;">Easy Apply Jobs</td>
                            <td style="padding: 12px; border-top: 1px solid #eee; text-align: right;">
                                <strong>{total_easy}</strong> <span style="color: #888;"><strong>({percent_easy:.2f}%)</strong></span>
                            </td>
                        </tr>
                        <tr>
                            <td style="padding: 12px; border-top: 1px solid #eee;">Applied Easy Apply Jobs</td>
                            <td style="padding: 12px; border-top: 1px solid #eee; text-align: right;">
                                <strong>{applied_easy}</strong> <span style="color: #888;"><strong>({percent_applied:.2f}%)</strong></span>
                            </td>
                        </tr>
                    </tbody>
                </table>

                <div style="margin-top: 40px;">
                    <h3 style="font-size: 18px; color: #0056b3; border-bottom: 1px solid #ccc; padding-bottom: 8px;">🚫 Non–Easy Apply Jobs</h3>
                    <ul style="padding-left: 20px; font-size: 15px; color: #444;">
                        {non_easy_html}
                    </ul>
                </div>
            </div>

            <div style="background-color: #f6f8fb; padding: 20px; text-align: center; font-size: 13px; color: #999;">
                This report was generated automatically by <strong>HireOne</strong>.
            </div>
        </div>
    </body>
    </html>
    """

def get_user_preferences_form_html():
    return """
    <!DOCTYPE html>
    <html lang="en">
    <head>
      <meta charset="UTF-8" />
      <title>User Preferences Form</title>
      <style>
        body {
          font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
          background-color: #f2f4f8;
          margin: 0;
          padding: 0;
        }
        .container {
          max-width: 750px;
          margin: 40px auto;
          background-color: #fff;
          border-radius: 10px;
          padding: 30px 40px;
          box-shadow: 0 10px 30px rgba(0, 0, 0, 0.07);
        }
        h2 {
          text-align: center;
          color: #0056b3;
          margin-bottom: 30px;
        }
        .form-row {
          display: flex;
          gap: 20px;
          margin-bottom: 20px;
        }
        .form-group {
          flex: 1;
          display: flex;
          flex-direction: column;
        }
        label {
          margin-bottom: 5px;
          font-weight: 600;
          color: #333;
        }
        input, select, textarea {
          padding: 10px;
          border: 1px solid #ccc;
          border-radius: 6px;
          font-size: 14px;
        }
        textarea {
          resize: vertical;
          min-height: 80px;
        }
        .submit-btn {
          margin-top: 30px;
          display: block;
          width: 100%;
          padding: 12px;
          background-color: #0056b3;
          color: white;
          font-weight: bold;
          font-size: 16px;
          border: none;
          border-radius: 6px;
          cursor: pointer;
        }
        .submit-btn:hover {
          background-color: #00408f;
        }
      </style>
    </head>
    <body>
      <div class="container">
        <h2>📄 User Preferences Form</h2>
        <form id="preferences-form">
            <div class="form-group">
              <label>Email</label>
              <input type="email" name="email" required />
            </div>
            <div class="form-row">
            <div class="form-group">
              <label>First Name</label>
              <input type="text" name="first_name" required />
            </div>
            <div class="form-group">
              <label>Last Name</label>
              <input type="text" name="last_name" required />
            </div>
          </div>

          <div class="form-row">
            <div class="form-group">
              <label>Position</label>
              <input type="text" name="position" required />
            </div>
            <div class="form-group">
              <label>Country Code</label>
              <input type="text" name="country_code" required />
            </div>
          </div>

          <div class="form-row">
            <div class="form-group">
              <label>Mobile Number</label>
              <input type="text" name="mobile_number" required />
            </div>
            <div class="form-group">
              <label>Nationality</label>
              <input type="text" name="nationality" required />
            </div>
          </div>

          <div class="form-row">
            <div class="form-group">
              <label>English Proficiency</label>
              <input type="text" name="english_proficiency" required />
            </div>
            <div class="form-group">
              <label>Arabic Proficiency</label>
              <input type="text" name="arabic_proficiency" />
            </div>
          </div>

          <div class="form-group">
            <label>User Skills (comma-separated)</label>
            <input type="text" name="user_skills" required />
          </div>

          <div class="form-group">
            <label>Headline</label>
            <input type="text" name="headline" required />
          </div>

          <div class="form-group">
            <label>Summary</label>
            <textarea name="summary" required></textarea>
          </div>

          <div class="form-group">
            <label>Cover Letter</label>
            <textarea name="cover_letter" required></textarea>
          </div>

          <div class="form-group">
            <label>Total Years of Experience</label>
            <input type="number" name="years_of_experience" required />
          </div>

          <button type="submit" class="submit-btn">Save Preferences</button>
        </form>
      </div>

      <script>
        document.getElementById('preferences-form').addEventListener('submit', async function (e) {
          e.preventDefault();

          const formData = {
            email: document.querySelector('[name="email"]').value,
            first_name: document.querySelector('[name="first_name"]').value,
            last_name: document.querySelector('[name="last_name"]').value,
            position: document.querySelector('[name="position"]').value,
            country_code: document.querySelector('[name="country_code"]').value,
            mobile_number: document.querySelector('[name="mobile_number"]').value,
            nationality: document.querySelector('[name="nationality"]').value,
            english_proficiency: document.querySelector('[name="english_proficiency"]').value,
            arabic_proficiency: document.querySelector('[name="arabic_proficiency"]').value,
            user_skills: document.querySelector('[name="user_skills"]').value.split(',').map(s => s.trim()),
            headline: document.querySelector('[name="headline"]').value,
            summary: document.querySelector('[name="summary"]').value,
            cover_letter: document.querySelector('[name="cover_letter"]').value,
            years_of_experience: parseInt(document.querySelector('[name="years_of_experience"]').value),
          };

          const res = await fetch('http://localhost:8000/api/preferences/update/', {
            method: 'PUT',
            headers: {
              'Content-Type': 'application/json'
            },
            body: JSON.stringify(formData)
          });

          let result;
          try {
                result = await res.json();
          } catch (e) {
                const text = await res.text();
                alert("Unexpected response:\n" + text);
                return;
            }

           if (res.ok) {
                alert("Preferences saved!");
            } else {
                alert("Error: " + JSON.stringify(result));
            }
        });
      </script>
    </body>
    </html>
    """

