from apps.jobs.models import UserJobs, JobStatus
from django.core.mail import EmailMessage

import random
import os
import  dotenv
dotenv.load_dotenv()

def prepare_job_report_data(user_id, start_date):
    jobs = UserJobs.objects.filter(user_id=user_id, updated_at__gte=start_date)
    total_jobs = jobs.count()

    easy_apply_jobs = jobs.filter(is_easy_apply=True)
    easy_apply_counts = easy_apply_jobs.count()

    direct_apply = jobs.filter(is_easy_apply=False)
    applied_easy = easy_apply_jobs.filter(status=JobStatus.APPLIED).count()
    in_progress_easy = easy_apply_jobs.filter(status=JobStatus.IN_PROGRESS).count()
    failed_easy = easy_apply_jobs.filter(status="Retry Scheduled").count()
    
    direct_jobs = jobs.filter(is_easy_apply=False)

    # Get easy_apply_jobs as list if full report is required later
    return {
        "total_jobs": total_jobs,
        "successful_easy": applied_easy,
        "easy_apply_total": easy_apply_counts,
        "direct_apply": direct_apply,
        "in_progress_easy": in_progress_easy,
        "failed_easy": failed_easy,
        "easy_apply_jobs": list(easy_apply_jobs),      # full list
        "direct_jobs": list(direct_jobs),# full list
    }

# def generate_report_html(frequency, start_date, now, report_data, report_type):
#     total_jobs = report_data["total_jobs"]
#     applied_easy = report_data["easy_apply_total"]
#     direct_jobs = len(report_data["direct_jobs"])
#     successful = report_data.get("successful_easy", 0)
#     in_progress = report_data.get("in_progress_easy", 0)
#     failed = report_data.get("failed_easy", 0)
#     non_easy_apply_jobs = report_data["direct_jobs"]

#     def render_metric_card(label, value, color="#77E58F", icon="📊"):
#         return f"""
#             <div class="metric-card">
#                 <div class="metric-icon">{icon}</div>
#                 <div class="metric-label">{label}</div>
#                 <div class="metric-value" style="color: {color};">{value}</div>
#             </div>
#         """
    
#     def render_easy_apply_breakdown():
#         return f"""
#         <div class="section-container">
#             <h3 class="section-title">
#                 <span class="title-icon">📈</span>
#                 <span>Easy Apply Status Breakdown</span>
#             </h3>
#             <div class="status-cards-container">    
#                 <!-- Successful -->
#                 <div class="status-card status-success">
#                     <div class="status-icon">✅</div>
#                     <div class="status-label">SUCCESSFUL</div>
#                     <div class="status-value">{successful}</div>
#                 </div>

#                 <!-- In Progress -->
#                 <div class="status-card status-progress">
#                     <div class="status-icon">⏳</div>
#                     <div class="status-label">IN PROGRESS</div>
#                     <div class="status-value">{in_progress}</div>
#                 </div>

#                 <!-- Failed -->
#                 <div class="status-card status-failed">
#                     <div class="status-icon">❌</div>
#                     <div class="status-label">FAILED</div>
#                     <div class="status-value">{failed}</div>
#                 </div>
#             </div>
#         </div>
#         """

#     def render_direct_apply_section():
#         if not non_easy_apply_jobs:
#             return f"""
#             <div class="section-container">
#                 <h3 class="section-title">
#                     <span class="title-icon">🎯</span>
#                     <span>External Apply Jobs</span>
#                 </h3>
#                 <div class="empty-state">
#                     No external apply jobs found for this period.
#                 </div>
#             </div>
#             """
        
#         # For short reports, only show the count
#         if report_type != "full":
#             return f"""
#             <div class="section-container">
#                 <h3 class="section-title">
#                     <span class="title-icon">🎯</span>
#                     <span>External Apply Jobs</span>
#                 </h3>
#                 <div class="external-summary-card">
#                     <div class="summary-icon">📋</div>
#                     <div class="summary-count">{len(non_easy_apply_jobs)} External Apply Jobs</div>
#                     <div class="summary-desc">Jobs requiring manual application process</div>
#                     <a href="{os.getenv('VIEW_JOBS_URL', '#')}" class="btn-primary">
#                         View All External Apply Jobs →
#                     </a>
#                 </div>
#             </div>
#             """
        
#         # For full reports, show job details
#         max_jobs_to_show = 5
#         jobs_to_show = random.sample(non_easy_apply_jobs, min(len(non_easy_apply_jobs), max_jobs_to_show))
#         jobs_html = ""
        
#         for i, job in enumerate(jobs_to_show, 1):
#             jobs_html += f"""
#             <div class="job-card">
#                 <div class="job-number">{i}</div>
#                 <div class="job-content">
#                     <div class="job-title">{job.job_title}</div>
#                     <div class="job-company">📍 {job.company_name}</div>
#                     <a href="{job.job_url}" class="job-link" target="_blank">
#                         View Job →
#                     </a>
#                 </div>
#             </div>
#             """
            
#         show_more = ""
#         remaining = len(non_easy_apply_jobs) - len(jobs_to_show)
#         if remaining > 0:
#             show_more = f"""
#             <div class="show-more-container">
#                 <a href="{os.getenv('VIEW_JOBS_URL', '#')}" class="btn-primary">
#                     View {remaining} More Jobs →
#                 </a>
#             </div>
#             """

#         # Add note about random selection for full reports
#         selection_note = f"""
#         <div class="info-note">
#             <strong>📝 Note:</strong> Showing {len(jobs_to_show)} randomly selected jobs from {len(non_easy_apply_jobs)} total External apply positions.
#         </div>
#         """ if len(non_easy_apply_jobs) > max_jobs_to_show else ""
            
#         return f"""
#         <div class="section-container">
#             <h3 class="section-title">
#                 <span class="title-icon">🎯</span>
#                 <span>External Apply Jobs ({len(non_easy_apply_jobs)} total)</span>
#             </h3>
#             <div class="jobs-list-container">
#                 {selection_note}
#                 <div class="jobs-list">
#                     {jobs_html}
#                 </div>
#                 {show_more}
#             </div>
#         </div>
#         """

#     # Generate LinkedIn icon as inline SVG for better compatibility
#     linkedin_icon = '''<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="#0077B5">
#         <path d="M19 0h-14c-2.761 0-5 2.239-5 5v14c0 2.761 2.239 5 5 5h14c2.762 0 5-2.239 5-5v-14c0-2.761-2.238-5-5-5zm-11 19h-3v-11h3v11zm-1.5-12.268c-.966 0-1.75-.79-1.75-1.764s.784-1.764 1.75-1.764 1.75.79 1.75 1.764-.783 1.764-1.75 1.764zm13.5 12.268h-3v-5.604c0-3.368-4-3.113-4 0v5.604h-3v-11h3v1.765c1.396-2.586 7-2.777 7 2.476v6.759z"/>
#     </svg>'''

#     return f"""
#     <!DOCTYPE html>
#     <html lang="en">    
#     <head>
#         <meta charset="UTF-8">
#         <meta name="viewport" content="width=device-width, initial-scale=1.0">
#         <title>Job Application Report - {frequency.capitalize()}</title>
#         <style>
#             * {{
#                 margin: 0;
#                 padding: 0;
#                 box-sizing: border-box;
#             }}
            
#             body {{
#                 font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
#                 line-height: 1.6;
#                 background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
#                 min-height: 100vh;
#                 padding: 20px;
#             }}
            
#             .main-container {{
#                 max-width: 1000px;
#                 margin: 0 auto;
#                 background: #ffffff;
#                 border-radius: 16px;
#                 overflow: hidden;
#                 box-shadow: 0 20px 40px rgba(0,0,0,0.15);
#             }}
            
#             /* Header Styles */
#             .header {{
#                 background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
#                 color: white;
#                 padding: 40px 30px;
#                 text-align: center;
#                 position: relative;
#             }}
            
#             .header-overlay {{
#                 position: absolute;
#                 top: 0;
#                 left: 0;
#                 right: 0;
#                 bottom: 0;
#                 background: rgba(255,255,255,0.05);
#                 backdrop-filter: blur(10px);
#             }}
            
#             .header-content {{
#                 position: relative;
#                 z-index: 1;
#             }}
            
#             .header-title {{
#                 font-size: 32px;
#                 font-weight: 700;
#                 margin-bottom: 8px;
#             }}
            
#             .header-subtitle {{
#                 font-size: 18px;
#                 font-weight: 500;
#                 opacity: 0.95;
#                 margin-bottom: 12px;
#             }}
            
#             .header-date {{
#                 background: rgba(255,255,255,0.2);
#                 display: inline-block;
#                 padding: 8px 16px;
#                 border-radius: 20px;
#                 font-size: 14px;
#             }}
            
#             /* Content Container */
#             .content {{
#                 padding: 30px;
#             }}
            
#             /* Section Styles */
#             .section-container {{
#                 margin-bottom: 35px;
#             }}
            
#             .section-title {{
#                 font-size: 22px;
#                 color: #333;
#                 margin-bottom: 24px;
#                 text-align: center;
#                 display: flex;
#                 align-items: center;
#                 justify-content: center;
#                 gap: 10px;
#             }}
            
#             .title-icon {{
#                 font-size: 24px;
#             }}
            
#             /* Metric Cards */
#             .metrics-container {{
#                 display: grid;
#                 grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
#                 gap: 20px;
#                 max-width: 850px;
#                 margin: 0 auto;
#             }}
            
#             .metric-card {{
#                 padding: 24px;
#                 border-radius: 12px;
#                 background: linear-gradient(135deg, #ffffff 0%, #f8fafd 100%);
#                 box-shadow: 0 4px 12px rgba(0,0,0,0.08);
#                 text-align: center;
#                 border: 1px solid #e8eef7;
#                 transition: transform 0.3s ease, box-shadow 0.3s ease;
#             }}
            
#             .metric-card:hover {{
#                 transform: translateY(-2px);
#                 box-shadow: 0 6px 20px rgba(0,0,0,0.12);
#             }}
            
#             .metric-icon {{
#                 font-size: 24px;
#                 margin-bottom: 12px;
#                 display: flex;
#                 justify-content: center;
#                 align-items: center;
#                 height: 30px;
#             }}
            
#             .metric-label {{
#                 font-size: 14px;
#                 color: #666;
#                 margin-bottom: 8px;
#                 font-weight: 500;
#                 text-transform: uppercase;
#                 letter-spacing: 0.5px;
#             }}
            
#             .metric-value {{
#                 font-size: 32px;
#                 font-weight: bold;
#             }}
            
#             /* Status Cards */
#             .status-cards-container {{
#                 display: grid;
#                 grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
#                 gap: 20px;
#                 max-width: 700px;
#                 margin: 0 auto;
#             }}
            
#             .status-card {{
#                 border-radius: 12px;
#                 padding: 24px;
#                 text-align: center;
#                 border-width: 2px;
#                 border-style: solid;
#                 transition: transform 0.3s ease;
#             }}
            
#             .status-card:hover {{
#                 transform: scale(1.02);
#             }}
            
#             .status-success {{
#                 background: #e8f5e8;
#                 border-color: #4caf50;
#             }}
            
#             .status-progress {{
#                 background: #fff3e0;
#                 border-color: #f39c12;
#             }}
            
#             .status-failed {{
#                 background: #ffebee;
#                 border-color: #e74c3c;
#             }}
            
#             .status-icon {{
#                 font-size: 32px;
#                 margin-bottom: 12px;
#             }}
            
#             .status-label {{
#                 font-size: 14px;
#                 font-weight: 700;
#                 margin-bottom: 8px;
#                 letter-spacing: 0.5px;
#             }}
            
#             .status-success .status-label {{
#                 color: #2e7d32;
#             }}
            
#             .status-progress .status-label {{
#                 color: #ef6c00;
#             }}
            
#             .status-failed .status-label {{
#                 color: #c62828;
#             }}
            
#             .status-value {{
#                 font-size: 28px;
#                 font-weight: 800;
#             }}
            
#             .status-success .status-value {{
#                 color: #2e7d32;
#             }}
            
#             .status-progress .status-value {{
#                 color: #ef6c00;
#             }}
            
#             .status-failed .status-value {{
#                 color: #c62828;
#             }}
            
#             /* External Summary Card */
#             .external-summary-card {{
#                 background: #fff3e0;
#                 border: 2px solid #ff9800;
#                 border-radius: 10px;
#                 padding: 20px;
#                 text-align: center;
#                 max-width: 450px;
#                 margin: 0 auto;
#             }}
            
#             .summary-icon {{
#                 font-size: 28px;
#                 margin-bottom: 10px;
#             }}
            
#             .summary-count {{
#                 font-size: 18px;
#                 font-weight: 600;
#                 color: #ef6c00;
#                 margin-bottom: 6px;
#             }}
            
#             .summary-desc {{
#                 font-size: 13px;
#                 color: #bf360c;
#                 margin-bottom: 16px;
#             }}
            
#             /* Job Cards */
#             .jobs-list-container {{
#                 max-width: 600px;
#                 margin: 0 auto;
#             }}
            
#             .jobs-list {{
#                 margin-bottom: 16px;
#             }}
            
#             .job-card {{
#                 background: #fff;
#                 border: 1px solid #e0e6ed;
#                 border-radius: 8px;
#                 padding: 16px;
#                 margin-bottom: 12px;
#                 display: flex;
#                 gap: 15px;
#                 align-items: flex-start;
#                 transition: box-shadow 0.3s ease;
#             }}
            
#             .job-card:hover {{
#                 box-shadow: 0 3px 10px rgba(0,0,0,0.1);
#             }}
            
#             .job-number {{
#                 background: linear-gradient(135deg, #667eea, #764ba2);
#                 color: white;
#                 width: 28px;
#                 height: 28px;
#                 border-radius: 50%;
#                 display: flex;
#                 align-items: center;
#                 justify-content: center;
#                 font-weight: bold;
#                 font-size: 14px;
#                 flex-shrink: 0;
#             }}
            
#             .job-content {{
#                 flex: 1;
#             }}
            
#             .job-title {{
#                 font-size: 15px;
#                 font-weight: 600;
#                 color: #333;
#                 margin-bottom: 5px;
#             }}
            
#             .job-company {{
#                 font-size: 13px;
#                 color: #666;
#                 margin-bottom: 10px;
#             }}
            
#             .job-link {{
#                 display: inline-block;
#                 font-size: 12px;
#                 color: #0056b3;
#                 text-decoration: none;
#                 background: #e3f2fd;
#                 padding: 5px 10px;
#                 border-radius: 5px;
#                 transition: background 0.3s ease;
#             }}
            
#             .job-link:hover {{
#                 background: #bbdefb;
#             }}
            
#             /* Buttons */
#             .btn-primary {{
#                 display: inline-block;
#                 background: linear-gradient(135deg, #667eea, #764ba2);
#                 color: white;
#                 padding: 10px 20px;
#                 border-radius: 6px;
#                 text-decoration: none;
#                 font-weight: 500;
#                 font-size: 14px;
#                 transition: transform 0.3s ease, box-shadow 0.3s ease;
#             }}
            
#             .btn-primary:hover {{
#                 transform: translateY(-2px);
#                 box-shadow: 0 4px 12px rgba(102, 126, 234, 0.4);
#             }}
            
#             .show-more-container {{
#                 text-align: center;
#                 margin-top: 16px;
#             }}
            
#             /* Info Note */
#             .info-note {{
#                 background: #fff3cd;
#                 border: 1px solid #ffeaa7;
#                 border-radius: 6px;
#                 padding: 12px;
#                 margin-bottom: 16px;
#                 font-size: 13px;
#                 color: #856404;
#             }}
            
#             /* Empty State */
#             .empty-state {{
#                 background: #f8f9fa;
#                 padding: 25px;
#                 border-radius: 8px;
#                 text-align: center;
#                 color: #666;
#                 max-width: 450px;
#                 margin: 0 auto;
#                 font-size: 14px;
#             }}
            
#             /* Footer */
#             .footer {{
#                 background: #f8fafd;
#                 text-align: center;
#                 padding: 20px;
#                 border-top: 1px solid #e8eef7;
#             }}
            
#             .footer-brand {{
#                 font-size: 13px;
#                 color: #666;
#                 margin-bottom: 5px;
#             }}
            
#             .footer-brand strong {{
#                 color: #0056b3;
#                 font-weight: 600;
#             }}
            
#             .footer-date {{
#                 font-size: 11px;
#                 color: #999;
#             }}
            
#             /* Mobile Responsive Styles */
#             @media (max-width: 768px) {{
#                 body {{
#                     padding: 10px;
#                 }}
                
#                 .header {{
#                     padding: 30px 20px;
#                 }}
                
#                 .header-title {{
#                     font-size: 26px;
#                 }}
                
#                 .header-subtitle {{
#                     font-size: 16px;
#                 }}
                
#                 .header-date {{
#                     font-size: 13px;
#                     padding: 6px 12px;
#                 }}
                
#                 .content {{
#                     padding: 20px;
#                 }}
                
#                 .section-title {{
#                     font-size: 18px;
#                     flex-wrap: wrap;
#                 }}
                
#                 .metrics-container {{
#                     grid-template-columns: 1fr;
#                     gap: 15px;
#                 }}
                
#                 .metric-card {{
#                     padding: 20px;
#                 }}
                
#                 .metric-value {{
#                     font-size: 28px;
#                 }}
                
#                 .status-cards-container {{
#                     grid-template-columns: 1fr;
#                     gap: 15px;
#                 }}
                
#                 .status-card {{
#                     padding: 20px;
#                 }}
                
#                 .job-card {{
#                     padding: 16px;
#                     flex-direction: column;
#                     gap: 12px;
#                 }}
                
#                 .job-number {{
#                     align-self: flex-start;
#                 }}
                
#                 .job-title {{
#                     font-size: 15px;
#                 }}
                
#                 .btn-primary {{
#                     padding: 10px 20px;
#                     font-size: 14px;
#                     display: block;
#                     text-align: center;
#                 }}
                
#                 .footer {{
#                     padding: 20px;
#                 }}
#             }}
            
#             @media (max-width: 480px) {{
#                 .header-title {{
#                     font-size: 22px;
#                 }}
                
#                 .metric-label {{
#                     font-size: 12px;
#                 }}
                
#                 .metric-value {{
#                     font-size: 24px;
#                 }}
                
#                 .status-value {{
#                     font-size: 24px;
#                 }}
                
#                 .section-title {{
#                     font-size: 16px;
#                 }}
#             }}
            
#             /* Print Styles */
#             @media print {{
#                 body {{
#                     background: white;
#                     padding: 0;
#                 }}
                
#                 .main-container {{
#                     box-shadow: none;
#                     border-radius: 0;
#                 }}
                
#                 .btn-primary {{
#                     display: none;
#                 }}
#             }}
#         </style>
#     </head>
#     <body>
#         <div class="main-container">
#             <!-- Header Section -->
#             <div class="header">
#                 <div class="header-overlay"></div>
#                 <div class="header-content">
#                     <h1 class="header-title">📊 Job Application Report</h1>
#                     <div class="header-subtitle">{frequency.capitalize()} Summary</div>
#                     <div class="header-date">
#                         📅 {start_date.strftime('%b %d, %Y')} → {now.strftime('%b %d, %Y')}
#                     </div>
#                 </div>
#             </div>

#             <!-- Main Content -->
#             <div class="content">
#                 <!-- Overview Metrics -->
#                 <div class="section-container">
#                     <h2 class="section-title">
#                         <span class="title-icon">📈</span>
#                         <span>Application Overview</span>
#                     </h2>
#                     <div class="metrics-container">
#                         {render_metric_card("Total Match Jobs", total_jobs, "#333", "📊")}
#                         {render_metric_card("External Apply", direct_jobs, "#ff9800", "🎯")}
#                         {render_metric_card("Easy Apply Jobs", applied_easy, "#4caf50", linkedin_icon)}
#                     </div>
#                 </div>

#                 <!-- Easy Apply Breakdown -->
#                 {render_easy_apply_breakdown()}

#                 <!-- Direct Apply Jobs Section -->
#                 {render_direct_apply_section()}
#             </div>

#             <!-- Footer -->
#             <div class="footer">
#                 <div class="footer-brand">
#                     Generated by <strong>HireOne</strong>
#                 </div>
#                 <div class="footer-date">
#                     Report generated on {now.strftime('%B %d, %Y at %I:%M %p')}
#                 </div>
#             </div>
#         </div>
#     </body>
#     </html>
#     """


def generate_report_html(frequency, start_date, now, report_data, report_type):
    total_jobs = report_data["total_jobs"]
    applied_easy = report_data["easy_apply_total"]
    direct_jobs = len(report_data["direct_jobs"])
    successful = report_data.get("successful_easy", 0)
    in_progress = report_data.get("in_progress_easy", 0)
    failed = report_data.get("failed_easy", 0)
    non_easy_apply_jobs = report_data["direct_jobs"]

    def render_metric_card(label, value, color="#77E58F", icon="📊"):
        return f"""
            <div class="metric-card">
                <div class="metric-icon">{icon}</div>
                <div class="metric-label">{label}</div>
                <div class="metric-value" style="color: {color};">{value}</div>
            </div>
        """
    
    def render_easy_apply_breakdown():
        return f"""
        <div class="section-container">
            <h3 class="section-title">
                <span class="title-icon">📈</span>
                <span>Easy Apply Status Breakdown</span>
            </h3>
            <div class="status-cards-container">    
                <!-- Successful -->
                <div class="status-card status-success">
                    <div class="status-icon">✅</div>
                    <div class="status-label">SUCCESSFUL</div>
                    <div class="status-value">{successful}</div>
                </div>

                <!-- In Progress -->
                <div class="status-card status-progress">
                    <div class="status-icon">⏳</div>
                    <div class="status-label">IN PROGRESS</div>
                    <div class="status-value">{in_progress}</div>
                </div>

                <!-- Failed -->
                <div class="status-card status-failed">
                    <div class="status-icon">❌</div>
                    <div class="status-label">FAILED</div>
                    <div class="status-value">{failed}</div>
                </div>
            </div>
        </div>
        """

    def render_direct_apply_section():
        if not non_easy_apply_jobs:
            return f"""
            <div class="section-container">
                <h3 class="section-title">
                    <span class="title-icon">🎯</span>
                    <span>External Apply Jobs</span>
                </h3>
                <div class="empty-state">
                    No external apply jobs found for this period.
                </div>
            </div>
            """
        
        # For short reports, only show the count
        if report_type != "full":
            return f"""
            <div class="section-container">
                <h3 class="section-title">
                    <span class="title-icon">🎯</span>
                    <span>External Apply Jobs</span>
                </h3>
                <div class="external-summary-card">
                    <div class="summary-icon">📋</div>
                    <div class="summary-count">{len(non_easy_apply_jobs)} External Apply Jobs</div>
                    <div class="summary-desc">Jobs requiring manual application process</div>
                    <a href="{os.getenv('VIEW_JOBS_URL', '#')}" class="btn-primary">
                        View All External Apply Jobs →
                    </a>
                </div>
            </div>
            """
        
        # For full reports, show job details
        max_jobs_to_show = 5
        jobs_to_show = random.sample(non_easy_apply_jobs, min(len(non_easy_apply_jobs), max_jobs_to_show))
        jobs_html = ""
        
        for i, job in enumerate(jobs_to_show, 1):
            jobs_html += f"""
            <div class="job-card">
                <div class="job-number">{i}</div>
                <div class="job-content">
                    <div class="job-title">{job.job_title}</div>
                    <div class="job-company">📍 {job.company_name}</div>
                    <a href="{job.job_url}" class="job-link" target="_blank">
                        View Job →
                    </a>
                </div>
            </div>
            """
            
        show_more = ""
        remaining = len(non_easy_apply_jobs) - len(jobs_to_show)
        if remaining > 0:
            show_more = f"""
            <div class="show-more-container">
                <a href="{os.getenv('VIEW_JOBS_URL', '#')}" class="btn-primary">
                    View {remaining} More Jobs →
                </a>
            </div>
            """

        # Add note about random selection for full reports
        selection_note = f"""
        <div class="info-note">
            <strong>📝 Note:</strong> Showing {len(jobs_to_show)} randomly selected jobs from {len(non_easy_apply_jobs)} total External apply positions.
        </div>
        """ if len(non_easy_apply_jobs) > max_jobs_to_show else ""
            
        return f"""
        <div class="section-container">
            <h3 class="section-title">
                <span class="title-icon">🎯</span>
                <span>External Apply Jobs ({len(non_easy_apply_jobs)} total)</span>
            </h3>
            <div class="jobs-list-container">
                {selection_note}
                <div class="jobs-list">
                    {jobs_html}
                </div>
                {show_more}
            </div>
        </div>
        """

    # Generate LinkedIn icon as inline SVG
    linkedin_icon = '''<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="#0077B5">
        <path d="M19 0h-14c-2.761 0-5 2.239-5 5v14c0 2.761 2.239 5 5 5h14c2.762 0 5-2.239 5-5v-14c0-2.761-2.238-5-5-5zm-11 19h-3v-11h3v11zm-1.5-12.268c-.966 0-1.75-.79-1.75-1.764s.784-1.764 1.75-1.764 1.75.79 1.75 1.764-.783 1.764-1.75 1.764zm13.5 12.268h-3v-5.604c0-3.368-4-3.113-4 0v5.604h-3v-11h3v1.765c1.396-2.586 7-2.777 7 2.476v6.759z"/>
    </svg>'''

    return f"""
    <!DOCTYPE html>
    <html lang="en">    
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Job Application Report - {frequency.capitalize()}</title>
        <style>
            * {{
                margin: 0;
                padding: 0;
                box-sizing: border-box;
            }}
            
            body {{
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
                line-height: 1.6;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                min-height: 100vh;
                padding: 20px;
            }}
            
            .main-container {{
                max-width: 1000px;
                margin: 0 auto;
                background: #ffffff;
                border-radius: 16px;
                overflow: hidden;
                box-shadow: 0 20px 40px rgba(0,0,0,0.15);
            }}
            
            /* Header Styles */
            .header {{
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                padding: 40px 30px;
                text-align: center;
                position: relative;
            }}
            
            .header-overlay {{
                position: absolute;
                top: 0;
                left: 0;
                right: 0;
                bottom: 0;
                background: rgba(255,255,255,0.05);
                backdrop-filter: blur(10px);
            }}
            
            .header-content {{
                position: relative;
                z-index: 1;
            }}
            
            .header-title {{
                font-size: 32px;
                font-weight: 700;
                margin-bottom: 8px;
            }}
            
            .header-subtitle {{
                font-size: 18px;
                font-weight: 500;
                opacity: 0.95;
                margin-bottom: 12px;
            }}
            
            .header-date {{
                background: rgba(255,255,255,0.2);
                display: inline-block;
                padding: 8px 16px;
                border-radius: 20px;
                font-size: 14px;
            }}
            
            /* Content Container */
            .content {{
                padding: 30px;
            }}
            
            /* Section Styles */
            .section-container {{
                margin-bottom: 35px;
            }}
            
            .section-title {{
                font-size: 22px;
                color: #333;
                margin-bottom: 24px;
                text-align: center;
                display: flex;
                align-items: center;
                justify-content: center;
                gap: 10px;
            }}
            
            .title-icon {{
                font-size: 24px;
            }}
            
            /* Metric Cards */
            .metrics-container {{
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
                gap: 20px;
                max-width: 850px;
                margin: 0 auto;
            }}
            
            .metric-card {{
                padding: 24px;
                border-radius: 12px;
                background: linear-gradient(135deg, #ffffff 0%, #f8fafd 100%);
                box-shadow: 0 4px 12px rgba(0,0,0,0.08);
                text-align: center;
                border: 1px solid #e8eef7;
                transition: transform 0.3s ease, box-shadow 0.3s ease;
            }}
            
            .metric-card:hover {{
                transform: translateY(-2px);
                box-shadow: 0 6px 20px rgba(0,0,0,0.12);
            }}
            
            .metric-icon {{
                font-size: 24px;
                margin-bottom: 12px;
                display: flex;
                justify-content: center;
                align-items: center;
                height: 30px;
            }}
            
            .metric-label {{
                font-size: 14px;
                color: #666;
                margin-bottom: 8px;
                font-weight: 500;
                text-transform: uppercase;
                letter-spacing: 0.5px;
            }}
            
            .metric-value {{
                font-size: 32px;
                font-weight: bold;
            }}
            
            /* Status Cards */
            .status-cards-container {{
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
                gap: 20px;
                max-width: 700px;
                margin: 0 auto;
            }}
            
            .status-card {{
                border-radius: 12px;
                padding: 24px;
                text-align: center;
                border-width: 2px;
                border-style: solid;
                transition: transform 0.3s ease;
            }}
            
            .status-card:hover {{
                transform: scale(1.02);
            }}
            
            .status-success {{
                background: #e8f5e8;
                border-color: #4caf50;
            }}
            
            .status-progress {{
                background: #fff3e0;
                border-color: #f39c12;
            }}
            
            .status-failed {{
                background: #ffebee;
                border-color: #e74c3c;
            }}
            
            .status-icon {{
                font-size: 32px;
                margin-bottom: 12px;
            }}
            
            .status-label {{
                font-size: 14px;
                font-weight: 700;
                margin-bottom: 8px;
                letter-spacing: 0.5px;
            }}
            
            .status-success .status-label {{
                color: #2e7d32;
            }}
            
            .status-progress .status-label {{
                color: #ef6c00;
            }}
            
            .status-failed .status-label {{
                color: #c62828;
            }}
            
            .status-value {{
                font-size: 28px;
                font-weight: 800;
            }}
            
            .status-success .status-value {{
                color: #2e7d32;
            }}
            
            .status-progress .status-value {{
                color: #ef6c00;
            }}
            
            .status-failed .status-value {{
                color: #c62828;
            }}
            
            /* External Summary Card */
            .external-summary-card {{
                background: #fff3e0;
                border: 2px solid #ff9800;
                border-radius: 10px;
                padding: 20px;
                text-align: center;
                max-width: 450px;
                margin: 0 auto;
            }}
            
            .summary-icon {{
                font-size: 28px;
                margin-bottom: 10px;
            }}
            
            .summary-count {{
                font-size: 18px;
                font-weight: 600;
                color: #ef6c00;
                margin-bottom: 6px;
            }}
            
            .summary-desc {{
                font-size: 13px;
                color: #bf360c;
                margin-bottom: 16px;
            }}
            
            /* Job Cards */
            .jobs-list-container {{
                max-width: 600px;
                margin: 0 auto;
            }}
            
            .jobs-list {{
                margin-bottom: 16px;
            }}
            
            .job-card {{
                background: #fff;
                border: 1px solid #e0e6ed;
                border-radius: 8px;
                padding: 16px;
                margin-bottom: 12px;
                display: flex;
                gap: 15px;
                align-items: flex-start;
                transition: box-shadow 0.3s ease;
            }}
            
            .job-card:hover {{
                box-shadow: 0 3px 10px rgba(0,0,0,0.1);
            }}
            
            .job-number {{
                background: linear-gradient(135deg, #667eea, #764ba2);
                color: white;
                width: 28px;
                height: 28px;
                border-radius: 50%;
                display: flex;
                align-items: center;
                justify-content: center;
                font-weight: bold;
                font-size: 14px;
                flex-shrink: 0;
            }}
            
            .job-content {{
                flex: 1;
            }}
            
            .job-title {{
                font-size: 15px;
                font-weight: 600;
                color: #333;
                margin-bottom: 5px;
            }}
            
            .job-company {{
                font-size: 13px;
                color: #666;
                margin-bottom: 10px;
            }}
            
            .job-link {{
                display: inline-block;
                font-size: 12px;
                color: #0056b3;
                text-decoration: none;
                background: #e3f2fd;
                padding: 5px 10px;
                border-radius: 5px;
                transition: background 0.3s ease;
            }}
            
            .job-link:hover {{
                background: #bbdefb;
            }}
            
            /* Buttons */
            .btn-primary {{
                display: inline-block;
                background: linear-gradient(135deg, #667eea, #764ba2);
                color: white;
                padding: 10px 20px;
                border-radius: 6px;
                text-decoration: none;
                font-weight: 500;
                font-size: 14px;
                transition: transform 0.3s ease, box-shadow 0.3s ease;
            }}
            
            .btn-primary:hover {{
                transform: translateY(-2px);
                box-shadow: 0 4px 12px rgba(102, 126, 234, 0.4);
            }}
            
            .show-more-container {{
                text-align: center;
                margin-top: 16px;
            }}
            
            /* Info Note */
            .info-note {{
                background: #fff3cd;
                border: 1px solid #ffeaa7;
                border-radius: 6px;
                padding: 12px;
                margin-bottom: 16px;
                font-size: 13px;
                color: #856404;
            }}
            
            /* Empty State */
            .empty-state {{
                background: #f8f9fa;
                padding: 25px;
                border-radius: 8px;
                text-align: center;
                color: #666;
                max-width: 450px;
                margin: 0 auto;
                font-size: 14px;
            }}
            
            /* Footer */
            .footer {{
                background: #f8fafd;
                text-align: center;
                padding: 20px;
                border-top: 1px solid #e8eef7;
            }}
            
            .footer-brand {{
                font-size: 13px;
                color: #666;
                margin-bottom: 5px;
            }}
            
            .footer-brand strong {{
                color: #0056b3;
                font-weight: 600;
            }}
            
            .footer-date {{
                font-size: 11px;
                color: #999;
            }}
            
            /* Mobile Responsive Styles */
            @media (max-width: 768px) {{
                body {{
                    padding: 10px;
                }}
                
                .header {{
                    padding: 30px 20px;
                }}
                
                .header-title {{
                    font-size: 26px;
                }}
                
                .header-subtitle {{
                    font-size: 16px;
                }}
                
                .header-date {{
                    font-size: 13px;
                    padding: 6px 12px;
                }}
                
                .content {{
                    padding: 20px;
                }}
                
                .section-title {{
                    font-size: 18px;
                    flex-wrap: wrap;
                }}
                
                .metrics-container {{
                    grid-template-columns: 1fr;
                    gap: 15px;
                }}
                
                .metric-card {{
                    padding: 20px;
                }}
                
                .metric-value {{
                    font-size: 28px;
                }}
                
                .status-cards-container {{
                    grid-template-columns: 1fr;
                    gap: 15px;
                }}
                
                .status-card {{
                    padding: 20px;
                }}
                
                .job-card {{
                    padding: 16px;
                    flex-direction: column;
                    gap: 12px;
                }}
                
                .job-number {{
                    align-self: flex-start;
                }}
                
                .job-title {{
                    font-size: 15px;
                }}
                
                .btn-primary {{
                    padding: 10px 20px;
                    font-size: 14px;
                    display: block;
                    text-align: center;
                }}
                
                .footer {{
                    padding: 20px;
                }}
            }}
            
            @media (max-width: 480px) {{
                .header-title {{
                    font-size: 22px;
                }}
                
                .metric-label {{
                    font-size: 12px;
                }}
                
                .metric-value {{
                    font-size: 24px;
                }}
                
                .status-value {{
                    font-size: 24px;
                }}
                
                .section-title {{
                    font-size: 16px;
                }}
            }}
            
            /* Print Styles */
            @media print {{
                body {{
                    background: white;
                    padding: 0;
                }}
                
                .main-container {{
                    box-shadow: none;
                    border-radius: 0;
                }}
                
                .btn-primary {{
                    display: none;
                }}
            }}
        </style>
    </head>
    <body>
        <div class="main-container">
            <!-- Header Section -->
            <div class="header">
                <div class="header-overlay"></div>
                <div class="header-content">
                    <h1 class="header-title">📊 Job Application Report</h1>
                    <div class="header-subtitle">{frequency.capitalize()} Summary</div>
                    <div class="header-date">
                        📅 {start_date.strftime('%b %d, %Y')} → {now.strftime('%b %d, %Y')}
                    </div>
                </div>
            </div>

            <!-- Main Content -->
            <div class="content">
                <!-- Overview Metrics -->
                <div class="section-container">
                    <h2 class="section-title">
                        <span class="title-icon">📈</span>
                        <span>Application Overview</span>
                    </h2>
                    <div class="metrics-container">
                        {render_metric_card("Total Match Jobs", total_jobs, "#333", "📊")}
                        {render_metric_card("External Apply", direct_jobs, "#ff9800", "🎯")}
                        {render_metric_card("Easy Apply Jobs", applied_easy, "#4caf50", linkedin_icon)}
                    </div>
                </div>

                <!-- Easy Apply Breakdown -->
                {render_easy_apply_breakdown()}

                <!-- Direct Apply Jobs Section -->
                {render_direct_apply_section()}
            </div>

            <!-- Footer -->
            <div class="footer">
                <div class="footer-brand">
                    Generated by <strong>HireOne</strong>
                </div>
                <div class="footer-date">
                    Report generated on {now.strftime('%B %d, %Y at %I:%M %p')}
                </div>
            </div>
        </div>
    </body>
    </html>
    """

def generate_manual_preferences_email(user_first_name=None):
    greeting = f"Hi {user_first_name}," if user_first_name else "Hi there,"

    return f"""
    <html>
    <head>
        <meta charset="UTF-8">
        <title>Complete Your Preferences</title>
    </head>
    <body style="background-color: #f4f6f8; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; padding: 0; margin: 0;">
        <div style="max-width: 600px; margin: 40px auto; background-color: #ffffff; padding: 30px; border-radius: 10px; box-shadow: 0 4px 15px rgba(0, 0, 0, 0.1);">
            <h2 style="color: #0056b3; margin-top: 0;">🚀 Complete Your Preferences</h2>
            <p style="font-size: 16px; color: #333;">{greeting}</p>
            <p style="font-size: 15px; color: #444;">
                We noticed that your preferences couldn’t be generated automatically. No worries! You can fill them out yourself using the secure form below.
            </p>
            <div style="text-align: center; margin: 30px 0;">
                <a href="https://cleverwayai.com/api/preferences/get-form/" 
                   style="display: inline-block; background-color: #0056b3; color: white; text-decoration: none; font-size: 16px; padding: 12px 24px; border-radius: 6px;">
                    Fill Out Preferences Form
                </a>
            </div>
            <p style="font-size: 14px; color: #777;">Thank you for helping us tailor the job search experience for you.</p>
            <p style="font-size: 14px; color: #555; margin-top: 40px;">– The HireOne Team</p>
        </div>
    </body>
    </html>
    """

def send_login_error_email(user_email, error_message):
    """
    Sends an HTML email to the user notifying them of a login failure error.
    """
    subject = "🚫Login Failed - LinkedIn Scraper"
    html_content = f"""
    <html>
    <head>
      <meta charset="UTF-8">
      <title>Login Error Notification</title>
    </head>
    <body style="background-color: #f4f6f9; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; margin: 0; padding: 0;">
      <div style="max-width: 650px; margin: 40px auto; background-color: #ffffff; border-radius: 10px; box-shadow: 0 10px 30px rgba(0,0,0,0.05); overflow: hidden;">
        <div style="background-color: #b71c1c; padding: 30px; color: white; text-align: center;">
          <h2 style="margin: 0;">⚠️ Login Error Detected</h2>
        </div>
        <div style="padding: 30px 40px;">
          <p style="font-size: 16px; color: #333;">
            Hello,
          </p>
          <p style="font-size: 16px; color: #333;">
            We encountered an issue while attempting to log in to your LinkedIn account:
          </p>
          <div style="margin: 20px 0; padding: 15px 20px; background-color: #ffecec; color: #a94442; border-left: 5px solid #d9534f; font-size: 15px; line-height: 1.6;">
            {error_message}
          </div>
          <p style="font-size: 15px; color: #555;">
            This error prevents us from continuing your job scraping process. Please log in manually to resolve any security or authentication prompts (e.g. captcha, 2FA), and then try again.
          </p>
          <p style="font-size: 15px; color: #555; margin-top: 25px;">
            If you need help, feel free to reply to this email.
          </p>
        </div>
        <div style="background-color: #f0f2f5; text-align: center; padding: 20px; font-size: 13px; color: #999;">
          This is an automated message from <strong>HireOne</strong> – your job search assistant.
        </div>
      </div>
    </body>
    </html>
    """
    try:
        email = EmailMessage(
            subject=subject,
            body=html_content,
            to=[user_email],
            from_email=f"{os.getenv("EMAIL_HOST_USER")}",
        )
        email.content_subtype = "html"
        email.send(fail_silently=False)
    except Exception as e:
        print(f"could not send email {e}")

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
          margin-bottom: 10px;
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
          margin-bottom: 10px;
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
              <label>Location</label>
              <input type="text" name="location" required />
            </div>
            <div class="form-group">
              <label>Nationality</label>
              <input type="text" name="nationality" required />
            </div>
          </div>
          <div class="form-row">
            <div class="form-group">
              <label> Job Position</label>
              <input type="text" name="position" required />
            </div>
            <div class="form-group">
                <label>Location</label>
                <input type="text" name="location" required />
            </div>
          </div>
          <div class="form-row">
            <div class="form-group">
              <label>Country Code</label>
              <input type="text" name="country_code" required />
            </div>
            <div class="form-group">
              <label>Mobile Number</label>
              <input type="text" name="mobile_number" required />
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
          <button type="submit" id="submit-button" class="submit-btn">Save Preferences</button>
        </form>
      </div>
      <script>
        const submitBtn = document.getElementById("submit-button");

        submitBtn.addEventListener("click", function (event) {
            event.preventDefault();

            const formData = {
                email: encodeURIComponent(document.querySelector('[name="email"]').value),
                first_name: encodeURIComponent(document.querySelector('[name="first_name"]').value),
                last_name: encodeURIComponent(document.querySelector('[name="last_name"]').value),
                position: encodeURIComponent(document.querySelector('[name="position"]').value),
                location: encodeURIComponent(document.querySelector('[name="location"]').value),
                country_code: encodeURIComponent(document.querySelector('[name="country_code"]').value),
                mobile_number: encodeURIComponent(document.querySelector('[name="mobile_number"]').value),
                nationality: encodeURIComponent(document.querySelector('[name="nationality"]').value),
                english_proficiency: encodeURIComponent(document.querySelector('[name="english_proficiency"]').value),
                arabic_proficiency: encodeURIComponent(document.querySelector('[name="arabic_proficiency"]').value),
                user_skills: encodeURIComponent(document.querySelector('[name="user_skills"]').value),
                headline: encodeURIComponent(document.querySelector('[name="headline"]').value),
                summary: encodeURIComponent(document.querySelector('[name="summary"]').value),
                cover_letter: encodeURIComponent(document.querySelector('[name="cover_letter"]').value),
                years_of_experience: encodeURIComponent(document.querySelector('[name="years_of_experience"]').value),
            };

            fetch("https://cleverwayai.com/api/preferences/update/", {
                method: "PUT",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify(formData)
            })
            .then(response => {
                if (response.ok) {
                    alert("Preferences saved successfully!");
                } else {
                    alert("Failed to save preferences.");
                }
            })
            .catch(error => {
                console.error("Error:", error);
                alert("An error occurred.");
            });
        });
      </script>
    </body>
    </html>
    """
