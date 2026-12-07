from fileinput import close
from posixpath import splitext
import sqlite3, webbrowser, sys, json, os, shutil, io, config, threading, subprocess
from datetime import datetime, date
from json import JSONEncoder
from zipfile import ZipFile
from dlcore import dispatch
from dlcore import x06 as dataLoading 
from time import sleep
import requests
from template_logger import tlogger

firstRun = True

if config.isPyzFile:
    ssurgo_portal_ui = 'resources/ssurgo_portal_UI.html' 
else:
    fullPath = sys.argv[0].split(os.sep)
    fullPath.pop()
    fullPath = "/".join(fullPath)
    ssurgo_portal_ui = fullPath + '/resources/ssurgo_portal_UI.html' 

try:
    from bottle import run, template, request, response, route, post, static_file, TEMPLATES, Bottle, redirect
except:
    pass

webpage = Bottle()
#logic to process template files from a PYZ file
if config.isPyzFile:
    #PYZ variables
    tail = '\\dphost\\webpage.py'
    zippath = __file__[0:(len(__file__) - len(tail))]
    def render_template(filePath):
        """Used to get templates from a PYZ file. Valid arguments for this method are plaintext and template"""
        with ZipFile(zippath) as dpzip:
            with io.TextIOWrapper(dpzip.open(filePath), encoding='utf-8') as templateResult:
                content = templateResult.readlines()
                plaintext = ''.join(content)
        dpzip.close()
        # Is there a difference between returning the plain text vs a template(plaintext) object? 
        """     Yes when doing template(plaintext) the python code is executed. This will cause parts of the template that rely
            on python variables not to load""" 
        try:
            return plaintext
        except:
            return print('error in render_template')

def defaultconverter(o):
    """Converts a date time into a more user friendly format"""
    if isinstance(o, datetime.date):
        return o.isoformat()
#-----------------------------------Bottle Route methods-------------------
@webpage.route('/tlogger/<logmsg>')
def post_log(logmsg):
    msgType, msgTxt = logmsg.split(':')
    if msgType == 'debug':
        tlogger.debug(msgTxt)
    elif msgType == 'warning':
        tlogger.warning(msgTxt)
    elif msgType == 'error':
        tlogger.error(msgTxt)
    elif msgType == 'critical':
        tlogger.critical(msgTxt)
    #Gets both 'info' messages and any incorrectly formatted msgTypes.
    else:
        tlogger.info(msgTxt)

@webpage.get('/SSURGOPortalURL')
def getSSURGOPortalURL():
    return config.static_config["versionURLs"]["SSURGOPortalURL"]

@webpage.route('/getVersion')
def get_version():
    #Errors might be due to no internet connection, server being down, version.txt missing, etc.
    try:
        verResp = requests.get(config.static_config["versionURLs"]["versionTxtURL"])
        if verResp.status_code == 200:
            return verResp.text
        else:
            response.status = 500
            return 'Error fetching version information'
    except Exception as e:
        response.status = 500
        return 'Error: ' + str(e)

@webpage.route('/startUp')
def getStartupInfo():
    checkVersionInfo()
    redirect('/SSURGOPortalUI')

#get request. Used on initial load. Imediately after initial load a post request is issued by ssurgo_portal_scripts.js to get the folder tree.
@webpage.route('/SSURGOPortalUI')
def display_SSURGOPortalUI():
    if config.isPyzFile == True:
        rendered_ssurgo_portal_ui = render_template(ssurgo_portal_ui)
        output = template(rendered_ssurgo_portal_ui)        
    else:
        output = template(ssurgo_portal_ui)        
    return output

#This can also be represented by @route('/start', method = 'post')
@webpage.post('/SSURGOPortalUI')
def ssurgoPortalUI_request():
    response = dispatch.Dispatch.dispatch(request.json)
    return response

@webpage.get('/logFile')
def getLogFile():
    if config.isPyzFile:
        return os.path.dirname(zippath)
    else: 
        return os.getcwd()

@webpage.post('/close')
def kill_server():
    if config.isPyzFile:
        sys.stderr.close()
    else:
        print("KILL SERVER COMMAND")

@webpage.post('/serverStatus')
def is_server_running():
    global firstRun
    if not firstRun:
        sleep(2)    
    firstRun = False
    return json.dumps({"running" : True})

#Checks if a file already exists & returns a boolean
@webpage.post('/fileExists')
def fileExists(): 
    failedFolders = []
    for folder in request.json:
        if not os.path.exists(folder):
            failedFolders.append(folder)
    return json.dumps({"failedfolders" : failedFolders})    

#Returns static files like JS and CSS
@webpage.route('/static/<filename>')
def server_static(filename):
    if config.isPyzFile:
        with ZipFile(zippath) as dpzip:
            with io.TextIOWrapper(dpzip.open('resources/' + filename), encoding='utf-8') as templateResult:
                content = templateResult.readlines()
                plaintext = ''.join(content)        
            dpzip.close()
            return template(plaintext)
    else:
        return static_file(filename, fullPath + "/resources/") 

@webpage.route('/static/css/<filename>')
def get_css(filename):
    if config.isPyzFile:
            response.body = render_template('resources/css/' + filename)
            response.content_type = "text/css; charset=UTF-8"
            return response
    else:
        return static_file(filename, fullPath + "/resources/css/")

#Returns images. CAN ONLY ACCCEPT SVG FILES.
@webpage.route('/static/images/<filename>')
def get_image(filename):
    if config.isPyzFile:
        response.body = render_template('resources/images/' + filename)
        response.content_type = "image/svg+xml"
        return response
    else:
        return static_file(filename, fullPath + "/resources/images/", "image/svg+xml")

#USWDS Routes
@webpage.route('/uswds/javascript/<filename>')
def server_static(filename):
    if config.isPyzFile:
        with ZipFile(zippath) as dpzip:
            with io.TextIOWrapper(dpzip.open('resources/uswds/javascript/' + filename), encoding='utf-8') as templateResult:
                content = templateResult.readlines()
                plaintext = ''.join(content)        
            dpzip.close()
            return plaintext
    else:
        return static_file(filename, fullPath + "/resources/uswds/javascript/") 

@webpage.route("/uswds/css/<filename>")
def get_uswds_css(filename):
    if config.isPyzFile:
            response.body = render_template('resources/uswds/css/' + filename)
            response.content_type = "text/css; charset=UTF-8"
            return response
    else:
        return static_file(filename, fullPath + "/resources/uswds/css/")
    
@webpage.route('/uswds/img/<filename>')
def get_uswds_image(filename):
    if config.isPyzFile:
        response.body = render_template('resources/uswds/images/' + filename)
        response.content_type = "image/svg+xml"
        return response
    else:
        return static_file(filename, fullPath + "/resources/uswds/images/", "image/svg+xml")

@webpage.route('/uswds/img/<iconType>/<filename>')
def get_nested_uswds_image(iconType, filename):
    if config.isPyzFile:
        response.body = render_template(f'resources/uswds/images/{iconType}/{filename}')
        response.content_type = "image/svg+xml"
        return response
    else:
        return static_file(filename, fullPath + "/resources/uswds/images/" + iconType, "image/svg+xml")
    
@webpage.route('/uswds/fonts/<fontFolder>/<filename>')
def get_font(fontFolder, filename):
        if config.isPyzFile:
            with ZipFile(zippath) as dpzip:
                with io.TextIOWrapper(dpzip.open('/resources/uswds/fonts/' + fontFolder + filename), encoding='utf-8') as templateResult:
                    content = templateResult.readlines()
                    plaintext = ''.join(content)
                dpzip.close()
            return template(plaintext)
        else:
            return static_file(filename, fullPath + "/resources/uswds/fonts/" + fontFolder)    

#Called from __main__.py.
def checkVersionInfo():    
    cookieVersion = request.get_cookie("ApplicationVersion")  
    configVersion = config.static_config["versionInformation"]
    if cookieVersion == None or cookieVersion != configVersion:
        TEMPLATES.clear()
        webpage.reset()
        response.set_cookie("ApplicationVersion", configVersion["ApplicationVersion"])
        response.set_cookie("SQLiteSSURGOTemplateVersion", configVersion["SQLiteSSURGOTemplateVersion"])
        response.set_cookie("SSURGOVersion", configVersion["SSURGOVersion"])

def runServer():
    """Main method for running the bottle server. Use threading to allow the webbrowser to execute after the server is started."""
    if config.isPyzFile:
        threading.Thread(target=run, kwargs={"app":webpage, "host":"localhost", "port":8083}).start()
    else:
        threading.Thread(target=run, kwargs={"app":webpage, "host":"localhost", "port":8083, "debug":True}).start()
    threading.Thread(target=webbrowser.open, args=['http://localhost:8083/startUp', 1, True], daemon=True).start()

def runServerDebugging(argv):
    if config.isPyzFile:
        threading.Thread(target=run, kwargs={"app":webpage, "host":"localhost", "port":8083}).start()
    else:
        threading.Thread(target=run, kwargs={"app":webpage, "host":"localhost", "port":8083, "debug":True}).start()
    subprocess.run(argv)