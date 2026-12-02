from datetime import datetime , timedelta , UTC , timezone , date
"""Getting current time and Doing Time math (now + timedelta)"""

#current UTC time
now = datetime.now(UTC)
print("Current UTC time:", now)

#add or subtract duration using timedelta
token_expiry = now + timedelta(minutes=30)
yesterday = now - timedelta(days=1)
print("Token expiry time:", token_expiry)
print("Yesterday's time:", yesterday)

if datetime.now(UTC)>token_expiry:
    print("Token has expired")

#subtracting two datetime objects gives a timedelta object

time_left = token_expiry - now
print(time_left.total_seconds())


"""converting between objects and strings
strftime = string from time (datetime to string)
strptime = string parsed time (string to datetime)
"""
    
clean_text = now.strftime("%d %b %Y , %I:%M %p") # meaning of %d , %b , %Y , %I , %M , %p are day of month , abbreviated month name , year , hour (12-hour clock) , minute , AM/PM
print(clean_text)

#String -> Object (when reading external text input)
date_string = "01 Jan 2023 , 12:00 PM"
date_object = datetime.strptime(date_string, "%d %b %Y , %I:%M %p")
print(date_object)
print(date_object.year)


"""Handling indian standard time (IST) and other timezones"""

ist_tz = timezone(timedelta(hours=5, minutes=30),name = "IST") # IST is UTC+5:30
utc_tz = datetime.now(UTC)

ist_now = utc_tz.astimezone(ist_tz)

print("UTC: ", utc_tz.strftime("%H:%M"))
print("IST: ", ist_now.strftime("%H:%M"))


today = date.today()
now = datetime.now(UTC)

print("Today's date:", today)
print("Current time:", now)


from zoneinfo import ZoneInfo
local_time = now.astimezone(ZoneInfo("Asia/Kolkata"))
print("Local time in Kolkata:", local_time.strftime("%H:%M"))
