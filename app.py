from flask import Flask, render_template, request, jsonify, redirect, url_for, session, send_file
import os
import json
import uuid
import time
import psutil
import sys
from datetime import datetime, timedelta
from werkzeug.utils import secure_filename
from werkzeug.security import check_password_hash, generate_password_hash
from rag_system import RAGSystem
import logging
from logging.handlers import RotatingFileHandler
import threading
import queue
from moviepy.editor import VideoFileClip
from openai import OpenAI

app = Flask(__name__)
app.secret_key = 'your-secret-key-change-this-in-production'

# Configuration
UPLOAD_FOLDER = 'uploads'
LOGS_FOLDER = 'logs'
SESSIONS_FOLDER = 'sessions'

ALLOWED_EXTENSIONS = {'pdf', 'docx', 'xlsx', 'csv', 'mp4', 'avi', 'mov', 'wmv', 'mkv'}

# Admin credentials
ADMIN_USERNAME = 'admin'
ADMIN_PASSWORD = generate_password_hash('admin10@')

# Developer admin credentials
DEV_USERNAME = 'dev'
DEV_PASSWORD = generate_password_hash('dev10@123123')

UI_THEME = "new"

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024  # 50MB max file size

# Ensure directories exist
for folder in [UPLOAD_FOLDER, LOGS_FOLDER, SESSIONS_FOLDER]:
    os.makedirs(folder, exist_ok=True)

# Add these endpoints to your app.py

import os
from flask import send_file, abort
from werkzeug.utils import secure_filename

# Video handling endpoints
def process_transcript(self, transcript_text: str, original_filename: str, category: str, doc_id: str = None, video_file_path: str = None) -> bool:
    """Process video transcript and store in vector database with video file reference"""
    try:
        print(f"=== PROCESSING VIDEO TRANSCRIPT ===")
        print(f"Original filename: {original_filename}")
        print(f"Category: {category}")
        print(f"Video file path: {video_file_path}")
        print(f"Transcript length: {len(transcript_text)} characters")
        
        if not transcript_text or len(transcript_text.strip()) < 10:
            print("Transcript too short or empty")
            logger.error("Transcript too short or empty")
            return False
        
        # Create document from transcript
        doc = Document(
            page_content=transcript_text,
            metadata={
                "source": original_filename,
                "file_type": "video_transcript",
                "category": category,
                "upload_time": datetime.now().isoformat(),
                "video_file_path": video_file_path  # Store video path
            }
        )
        
        # Split transcript into chunks
        chunks = self.text_splitter.split_documents([doc])
        print(f"Created {len(chunks)} chunks from transcript")
        
        if not chunks:
            print("No chunks created from transcript")
            logger.error("No chunks created from transcript")
            return False
        
        # Use provided doc_id or generate new one
        if not doc_id:
            doc_id = str(uuid.uuid4())
        
        print(f"Document ID: {doc_id}")
        
        # Update metadata for all chunks
        for i, chunk in enumerate(chunks):
            chunk.metadata.update({
                "doc_id": doc_id,
                "filename": original_filename,
                "category": category,
                "chunk_id": i,
                "upload_time": datetime.now().isoformat(),
                "content_type": "video_transcript",
                "video_file_path": video_file_path
            })
        
        # Add to vector store
        if category not in self.vector_stores:
            print(f"Creating new vector store for category: {category}")
            vector_store = FAISS.from_documents(chunks, self.embeddings)
            self.vector_stores[category] = vector_store
        else:
            print(f"Adding to existing vector store for category: {category}")
            self.vector_stores[category].add_documents(chunks)
        
        # Save FAISS index
        index_path = os.path.join(self.faiss_dir, category)
        self.vector_stores[category].save_local(index_path)
        print(f"Saved FAISS index to: {index_path}")
        
        # Save document metadata with video file path
        self.documents[doc_id] = {
            "id": doc_id,
            "filename": original_filename,
            "file_path": "",  # No physical file path for transcript
            "video_file_path": video_file_path,  # Store video file path
            "category": category,
            "upload_time": datetime.now().isoformat(),
            "chunk_count": len(chunks),
            "file_type": "video_transcript",
            "transcript_length": len(transcript_text),
            "transcript_text": transcript_text  # Store for recovery
        }
        
        self._save_documents()
        
        print(f"SUCCESS: Successfully processed video transcript {original_filename}")
        print(f"Video stored at: {video_file_path}")
        print(f"Vector store now has {self.vector_stores[category].index.ntotal} vectors")
        print(f"=== TRANSCRIPT PROCESSING COMPLETE ===")
        
        logger.info(f"Processed video transcript {original_filename} with {len(chunks)} chunks in category {category}")
        return True
        
    except Exception as e:
        print(f"ERROR: Error processing transcript {original_filename}: {e}")
        logger.error(f"Error processing transcript {original_filename}: {e}")
        return False

@app.route('/api/get_video_url', methods=['POST'])
def get_video_url():
    """Get video URL or path for a given filename"""
    try:
        data = request.get_json()
        filename = data.get('filename')
        category = data.get('category')
        
        if not filename or not category:
            return jsonify({
                'success': False,
                'message': 'Filename and category are required'
            })
        
        logger.info(f"Looking for video: {filename} in category: {category}")
        
        # Search for the video file in documents
        video_doc = None
        for doc_id, doc_data in rag_system.documents.items():
            if (doc_data.get('filename') == filename and 
                doc_data.get('category') == category and 
                doc_data.get('file_type') == 'video_transcript'):
                video_doc = doc_data
                logger.info(f"Found video document: {doc_id}")
                break
        
        if not video_doc:
            logger.warning(f"Video not found: {filename} in {category}")
            return jsonify({
                'success': False,
                'message': 'Video not found in database'
            })
        
        # Check if video file path is stored in metadata
        video_file_path = video_doc.get('video_file_path')
        logger.info(f"Video file path from DB: {video_file_path}")
        
        if video_file_path and os.path.exists(video_file_path):
            # Video file exists at stored path
            video_filename = os.path.basename(video_file_path)
            return jsonify({
                'success': True,
                'video_url': f'/api/serve_video/{secure_filename(video_filename)}',
                'video_path': video_file_path,
                'message': 'Video found'
            })
        else:
            # Try to find video by searching uploads folder
            upload_folder = app.config['UPLOAD_FOLDER']
            video_extensions = ['.mp4', '.avi', '.mov', '.wmv', '.mkv']
            base_filename = os.path.splitext(filename)[0]
            
            found_video = None
            # Check uploads/videos folder
            videos_folder = os.path.join(upload_folder, 'videos')
            if os.path.exists(videos_folder):
                for file in os.listdir(videos_folder):
                    file_base = os.path.splitext(file)[0]
                    file_ext = os.path.splitext(file)[1].lower()
                    
                    if (file_ext in video_extensions and 
                        (base_filename in file_base or file_base in base_filename)):
                        found_video = os.path.join(videos_folder, file)
                        break
            
            # Check root uploads folder
            if not found_video and os.path.exists(upload_folder):
                for file in os.listdir(upload_folder):
                    file_base = os.path.splitext(file)[0]
                    file_ext = os.path.splitext(file)[1].lower()
                    
                    if (file_ext in video_extensions and 
                        (base_filename in file_base or file_base in base_filename)):
                        found_video = os.path.join(upload_folder, file)
                        break
            
            if found_video:
                video_filename = os.path.basename(found_video)
                return jsonify({
                    'success': True,
                    'video_url': f'/api/serve_video/{secure_filename(video_filename)}',
                    'video_path': found_video,
                    'message': 'Video found by search'
                })
            else:
                return jsonify({
                    'success': False,
                    'message': 'Original video file not found on server',
                    'note': 'The video transcript is available but the original video file may have been moved or deleted',
                    'searched_path': video_file_path
                })
    
    except Exception as e:
        logger.error(f"Error getting video URL: {e}")
        return jsonify({
            'success': False,
            'message': f'Error retrieving video: {str(e)}'
        })

@app.route('/api/serve_video/<filename>')
def serve_video(filename):
    """Serve video files securely with better error handling"""
    try:
        filename = secure_filename(filename)
        logger.info(f"Attempting to serve video: {filename}")
        
        # Try multiple locations
        possible_paths = [
            os.path.join(app.config['UPLOAD_FOLDER'], 'videos', filename),
            os.path.join(app.config['UPLOAD_FOLDER'], filename)
        ]
        
        video_path = None
        for path in possible_paths:
            if os.path.exists(path):
                video_path = path
                break
        
        if not video_path:
            logger.error(f"Video file not found in any location: {filename}")
            logger.error(f"Searched paths: {possible_paths}")
            abort(404)
        
        # Verify it's a video file
        video_extensions = ['.mp4', '.avi', '.mov', '.wmv', '.mkv']
        file_ext = os.path.splitext(filename)[1].lower()
        
        if file_ext not in video_extensions:
            logger.error(f"Invalid video file type: {file_ext}")
            abort(400)
        
        # Check file size
        file_size = os.path.getsize(video_path)
        logger.info(f"Serving video from: {video_path} (Size: {file_size} bytes)")
        
        if file_size == 0:
            logger.error(f"Video file is empty: {video_path}")
            abort(404)
        
        # Serve the file with proper MIME type
        mimetype = f'video/{file_ext[1:]}'
        if file_ext == '.mp4':
            mimetype = 'video/mp4'
        elif file_ext == '.avi':
            mimetype = 'video/x-msvideo'
        elif file_ext == '.mov':
            mimetype = 'video/quicktime'
        
        return send_file(
            video_path,
            as_attachment=False,
            mimetype=mimetype,
            conditional=True,
            download_name=None
        )
        
    except Exception as e:
        logger.error(f"Error serving video {filename}: {e}")
        logger.error(f"Exception details: {str(e)}")
        abort(500)

@app.route('/api/debug/check_video/<filename>')

def check_video_file(filename):
    """Debug endpoint to check if video file exists"""
    try:
        # Decode the filename
        filename = secure_filename(filename)
        
        # Check multiple possible locations
        locations = [
            os.path.join(app.config['UPLOAD_FOLDER'], 'videos', filename),
            os.path.join(app.config['UPLOAD_FOLDER'], filename),
        ]
        
        results = {}
        for location in locations:
            results[location] = {
                'exists': os.path.exists(location),
                'size': os.path.getsize(location) if os.path.exists(location) else 0,
                'is_file': os.path.isfile(location) if os.path.exists(location) else False
            }
        
        return jsonify({
            'filename': filename,
            'upload_folder': app.config['UPLOAD_FOLDER'],
            'locations_checked': results
        })
        
    except Exception as e:
        return jsonify({'error': str(e)})
@app.route('/api/list_videos/<category>')
def list_videos(category):
    """List all videos in a category"""
    try:
        videos = []
        
        for doc_id, doc_data in rag_system.documents.items():
            if (doc_data.get('category') == category and 
                doc_data.get('file_type') == 'video_transcript'):
                
                video_info = {
                    'id': doc_id,
                    'filename': doc_data.get('filename'),
                    'upload_time': doc_data.get('upload_time'),
                    'transcript_length': doc_data.get('transcript_length', 0),
                    'chunk_count': doc_data.get('chunk_count', 0)
                }
                
                # Check if original video file exists
                upload_folder = app.config['UPLOAD_FOLDER']
                base_filename = os.path.splitext(video_info['filename'])[0]
                video_extensions = ['.mp4', '.avi', '.mov', '.wmv', '.mkv']
                
                video_exists = False
                if os.path.exists(upload_folder):
                    for file in os.listdir(upload_folder):
                        file_base = os.path.splitext(file)[0]
                        file_ext = os.path.splitext(file)[1].lower()
                        
                        if (file_ext in video_extensions and 
                            (file_base == base_filename or base_filename in file_base)):
                            video_exists = True
                            break
                
                video_info['video_available'] = video_exists
                videos.append(video_info)
        
        return jsonify({
            'success': True,
            'videos': videos,
            'count': len(videos)
        })
    
    except Exception as e:
        logger.error(f"Error listing videos for category {category}: {e}")
        return jsonify({
            'success': False,
            'message': f'Error listing videos: {str(e)}'
        })

@app.route('/api/video_info/<doc_id>')
def get_video_info(doc_id):
    """Get detailed information about a specific video"""
    try:
        if doc_id not in rag_system.documents:
            return jsonify({
                'success': False,
                'message': 'Video not found'
            })
        
        doc_data = rag_system.documents[doc_id]
        
        if doc_data.get('file_type') != 'video_transcript':
            return jsonify({
                'success': False,
                'message': 'Document is not a video transcript'
            })
        
        video_info = {
            'id': doc_id,
            'filename': doc_data.get('filename'),
            'category': doc_data.get('category'),
            'upload_time': doc_data.get('upload_time'),
            'transcript_length': doc_data.get('transcript_length', 0),
            'chunk_count': doc_data.get('chunk_count', 0)
        }
        
        # Check if original video file exists
        upload_folder = app.config['UPLOAD_FOLDER']
        base_filename = os.path.splitext(video_info['filename'])[0]
        video_extensions = ['.mp4', '.avi', '.mov', '.wmv', '.mkv']
        
        original_video_file = None
        if os.path.exists(upload_folder):
            for file in os.listdir(upload_folder):
                file_base = os.path.splitext(file)[0]
                file_ext = os.path.splitext(file)[1].lower()
                
                if (file_ext in video_extensions and 
                    (file_base == base_filename or base_filename in file_base)):
                    original_video_file = file
                    break
        
        video_info['original_video_file'] = original_video_file
        video_info['video_available'] = original_video_file is not None
        
        if original_video_file:
            video_path = os.path.join(upload_folder, original_video_file)
            video_info['video_size'] = os.path.getsize(video_path)
            video_info['video_url'] = f'/api/serve_video/{secure_filename(original_video_file)}'
        
        return jsonify({
            'success': True,
            'video_info': video_info
        })
    
    except Exception as e:
        logger.error(f"Error getting video info for {doc_id}: {e}")
        return jsonify({
            'success': False,
            'message': f'Error retrieving video info: {str(e)}'
        })

# Update the chat API to include video source information
@app.route('/api/chat', methods=['POST'])
def chat_api():
    start_time = time.time()
    session_id = session_tracker.get_session_id()
    
    try:
        data = request.get_json()
        query = data.get('query', '').strip()
        category = data.get('category', '').strip()
        
        if not query:
            return jsonify({'success': False, 'message': 'Query is required'})
        
        if not category:
            return jsonify({'success': False, 'message': 'Category is required'})
        
        # Log the user message
        session_tracker.add_message(session_id, 'user', query, category)
        
        # Get response from RAG system with enhanced error handling
        try:
            logger.info(f"Processing query: '{query}' in category: '{category}'")
            
            # Check if RAG system is properly initialized
            if not hasattr(rag_system, 'document_manager') or not rag_system.document_manager:
                logger.error("RAG system not properly initialized")
                return jsonify({
                    'success': False, 
                    'message': 'System not ready. Please try again in a moment.'
                })
            
            # Check if category exists and has documents
            docs_in_category = rag_system.document_manager.get_documents_by_category(category)
            if not docs_in_category:
                logger.warning(f"No documents found in category: {category}")
                return jsonify({
                    'success': False,
                    'message': f'No documents available in category "{category}". Please upload some documents first or try a different category.'
                })
            
            logger.info(f"Found {len(docs_in_category)} documents in category '{category}'")
            
            response = rag_system.query(query, category)
            
            # Check if we got a valid response
            if not response or not response.answer:
                logger.error("RAG system returned empty response")
                return jsonify({
                    'success': False,
                    'message': 'No response generated. Please try rephrasing your question.'
                })
                
            logger.info(f"Successfully generated response with {len(response.sources)} sources")
            
        except Exception as rag_error:
            logger.error(f"RAG system error: {str(rag_error)}")
            return jsonify({
                'success': False,
                'message': f'Failed to process query: {str(rag_error)}'
            })
        
        # Calculate processing time
        processing_time = round((time.time() - start_time) * 1000)
        request.processing_time = processing_time
        
        # Enhance sources with video information
        enhanced_sources = []
        if response.sources:
            for source in response.sources:
                enhanced_source = source.copy()
                
                # Check if this source is from a video transcript
                filename = source.get('filename', '')
                for doc_id, doc_data in rag_system.documents.items():
                    if (doc_data.get('filename') == filename and 
                        doc_data.get('file_type') == 'video_transcript'):
                        enhanced_source['source_type'] = 'video_transcript'
                        enhanced_source['is_video'] = True
                        enhanced_source['doc_id'] = doc_id
                        break
                else:
                    enhanced_source['source_type'] = 'document'
                    enhanced_source['is_video'] = False
                
                enhanced_sources.append(enhanced_source)
        
        # Log the assistant response
        session_tracker.add_message(session_id, 'assistant', response.answer, category, enhanced_sources)
        
        logger.info(f"Chat query processed in {processing_time}ms for session {session_id}")
        
        return jsonify({
            'success': True,
            'response': response.answer,
            'sources': enhanced_sources
        })
    
    except Exception as e:
        logger.error(f"Error in chat: {str(e)}")
        return jsonify({'success': False, 'message': 'Failed to process query'})

@app.route('/api/chat/stream', methods=['GET', 'POST'])
def chat_api_stream():
    """Streaming chat API endpoint using Server-Sent Events"""
    from flask import Response
    import json
    
    try:
        # Extract data from request context before creating generator
        start_time = time.time()
        session_id = session_tracker.get_session_id()
        
        # Handle both GET and POST requests
        if request.method == 'GET':
            query = request.args.get('query', '').strip()
            category = request.args.get('category', '').strip()
        else:
            data = request.get_json()
            if not data:
                return jsonify({'error': 'Invalid JSON data'}), 400
            query = data.get('query', '').strip()
            category = data.get('category', '').strip()
        
        if not query:
            return jsonify({'error': 'Query is required'}), 400
        
        if not category:
            return jsonify({'error': 'Category is required'}), 400
            
        logger.info(f"Starting streaming for query: '{query}' in category: '{category}', session: {session_id}")
        
        def generate_stream():
            try:
                # Log the user message (using session_id captured from request context)
                session_tracker.add_message(session_id, 'user', query, category)
                
                # Send initial metadata
                yield f"data: {json.dumps({'type': 'start', 'query': query, 'category': category})}\n\n"
                
                # Get streaming response from RAG system
                full_response = ""
                sources = []
                
                for token in rag_system.query_stream(query, category):
                    if isinstance(token, dict):
                        # Handle metadata (sources, etc.)
                        if 'sources' in token:
                            sources = token['sources']
                        elif 'token' in token:
                            full_response += token['token']
                            yield f"data: {json.dumps({'type': 'token', 'content': token['token']})}\n\n"
                    else:
                        # Handle simple string tokens
                        full_response += token
                        yield f"data: {json.dumps({'type': 'token', 'content': token})}\n\n"
                
                # Enhance sources with video information
                enhanced_sources = []
                if sources:
                    for source in sources:
                        enhanced_source = source.copy()
                        
                        # Check if this source is from a video transcript
                        filename = source.get('filename', '')
                        for doc_id, doc_data in rag_system.documents.items():
                            if (doc_data.get('filename') == filename and 
                                doc_data.get('file_type') == 'video_transcript'):
                                enhanced_source['source_type'] = 'video_transcript'
                                enhanced_source['is_video'] = True
                                enhanced_source['doc_id'] = doc_id
                                break
                        else:
                            enhanced_source['source_type'] = 'document'
                            enhanced_source['is_video'] = False
                        
                        enhanced_sources.append(enhanced_source)
                
                # Calculate processing time
                processing_time = round((time.time() - start_time) * 1000)
                
                # Log the assistant response
                session_tracker.add_message(session_id, 'assistant', full_response, category, enhanced_sources, processing_time)
                
                # Send completion with sources
                yield f"data: {json.dumps({'type': 'complete', 'sources': enhanced_sources, 'processing_time': processing_time})}\n\n"
                
                logger.info(f"Streaming chat query processed in {processing_time}ms for session {session_id}")
                
            except Exception as e:
                logger.error(f"Error during streaming: {str(e)}")
                yield f"data: {json.dumps({'type': 'error', 'message': 'Failed to process query'})}\n\n"
        
        return Response(
            generate_stream(),
            mimetype='text/event-stream',
            headers={
                'Cache-Control': 'no-cache',
                'Connection': 'keep-alive',
                'Access-Control-Allow-Origin': '*',
                'Access-Control-Allow-Headers': 'Cache-Control'
            }
        )
    
    except Exception as e:
        logger.error(f"Error in streaming chat initialization: {str(e)}")
        import traceback
        logger.error(f"Streaming initialization error traceback: {traceback.format_exc()}")
        return jsonify({'error': f'Failed to initialize streaming: {str(e)}'}), 500

@app.route('/api/sessions', methods=['GET'])
def get_sessions():
    """Get session statistics and recent chat information"""
    try:
        # Load sessions data
        sessions_file = os.path.join(SESSIONS_FOLDER, 'sessions.json')
        if not os.path.exists(sessions_file):
            return jsonify({
                'success': True,
                'active_chats': 0,
                'recent_chats': []
            })
        
        with open(sessions_file, 'r') as f:
            sessions_data = json.load(f)
        
        # Count active sessions (all sessions with messages)
        active_sessions = []
        recent_chats = []
        
        for session_id, session_data in sessions_data.items():
            if 'messages' in session_data and session_data['messages']:
                # Get the first user message as chat title
                first_user_message = None
                for msg in session_data['messages']:
                    if msg.get('role') == 'user':
                        first_user_message = msg.get('content', '')
                        break
                
                if first_user_message:
                    # Parse timestamp
                    try:
                        start_time = datetime.fromisoformat(session_data.get('start_time', ''))
                        
                        # Consider all sessions with messages as active
                        active_sessions.append(session_id)
                        
                        # Add to recent chats (limit to 10 most recent)
                        chat_title = first_user_message[:50] + '...' if len(first_user_message) > 50 else first_user_message
                        recent_chats.append({
                            'session_id': session_id,
                            'title': chat_title,
                            'timestamp': start_time.strftime('%H:%M'),
                            'category': session_data.get('category', 'Unknown'),
                            'message_count': len(session_data['messages'])
                        })
                        
                    except (ValueError, TypeError) as e:
                        logger.warning(f"Error parsing session timestamp: {e}")
                        # Still count as active even if timestamp parsing fails
                        active_sessions.append(session_id)
                        chat_title = first_user_message[:50] + '...' if len(first_user_message) > 50 else first_user_message
                        recent_chats.append({
                            'session_id': session_id,
                            'title': chat_title,
                            'timestamp': 'Unknown',
                            'category': session_data.get('category', 'Unknown'),
                            'message_count': len(session_data['messages'])
                        })
                        continue
        
        # Sort recent chats by start time (most recent first)
        recent_chats.sort(key=lambda x: sessions_data[x['session_id']].get('start_time', ''), reverse=True)
        recent_chats = recent_chats[:10]  # Limit to 10 most recent
        
        return jsonify({
            'success': True,
            'active_chats': len(active_sessions),
            'recent_chats': recent_chats
        })
        
    except Exception as e:
        logger.error(f"Error fetching sessions: {str(e)}")
        return jsonify({
            'success': False,
            'message': 'Failed to fetch session data',
            'active_chats': 0,
            'recent_chats': []
        })

# Add after existing configurations
PROCESSING_FOLDER = 'processing'
os.makedirs(PROCESSING_FOLDER, exist_ok=True)

# Add video processing queue
video_processing_queue = queue.Queue()
processing_status = {}  # Track processing status

# Video processing function
def process_video_to_transcript(file_path, original_filename, category, doc_id):
    """Convert video to MP3 and transcribe using OpenAI Whisper - Keep original video"""
    try:
        processing_status[doc_id] = {
            'status': 'converting',
            'message': 'Converting video to audio...',
            'progress': 25
        }
        
        # Create a permanent video directory
        video_storage_dir = os.path.join(app.config['UPLOAD_FOLDER'], 'videos')
        os.makedirs(video_storage_dir, exist_ok=True)
        
        # Move video to permanent storage with a clean name
        video_extension = os.path.splitext(original_filename)[1].lower()
        clean_filename = f"{doc_id}_{secure_filename(original_filename)}"
        permanent_video_path = os.path.join(video_storage_dir, clean_filename)
        
        # Copy video to permanent location (don't move, in case of processing failure)
        import shutil
        shutil.copy2(file_path, permanent_video_path)
        logger.info(f"Video saved to permanent storage: {permanent_video_path}")
        
        # Convert video to MP3 for transcription
        video_clip = VideoFileClip(file_path)
        audio_path = os.path.join(PROCESSING_FOLDER, f"{doc_id}.mp3")
        video_clip.audio.write_audiofile(audio_path, verbose=False, logger=None)
        video_clip.close()
        
        processing_status[doc_id] = {
            'status': 'transcribing',
            'message': 'Transcribing audio...',
            'progress': 50
        }
        
        # Transcribe using OpenAI Whisper
        client = OpenAI(api_key=rag_system.api_key)
        with open(audio_path, 'rb') as audio_file:
            transcript = client.audio.transcriptions.create(
                model="whisper-1",
                file=audio_file,
                response_format="text"
            )
        
        processing_status[doc_id] = {
            'status': 'indexing',
            'message': 'Adding to knowledge base...',
            'progress': 75
        }
        
        # Process transcript as document with video file reference
        success = rag_system.process_transcript(
            transcript, 
            original_filename, 
            category, 
            doc_id,
            video_file_path=permanent_video_path  # Pass video path
        )
        
        # Cleanup temporary files only
        if os.path.exists(audio_path):
            os.remove(audio_path)
        if os.path.exists(file_path) and file_path != permanent_video_path:
            os.remove(file_path)  # Remove temp upload file, keep permanent video
        
        if success:
            processing_status[doc_id] = {
                'status': 'completed',
                'message': 'Video processed successfully!',
                'progress': 100,
                'video_path': permanent_video_path
            }
            logger.info(f"Video processing completed: {original_filename}")
        else:
            processing_status[doc_id] = {
                'status': 'failed',
                'message': 'Failed to process transcript',
                'progress': 0
            }
            # If processing failed, remove the permanent video
            if os.path.exists(permanent_video_path):
                os.remove(permanent_video_path)
            
    except Exception as e:
        logger.error(f"Error processing video {original_filename}: {e}")
        processing_status[doc_id] = {
            'status': 'failed',
            'message': f'Processing failed: {str(e)}',
            'progress': 0
        }
        
        # Cleanup on error
        if 'permanent_video_path' in locals() and os.path.exists(permanent_video_path):
            os.remove(permanent_video_path)

# Background video processor
def video_processor_worker():
    """Background worker to process videos"""
    while True:
        try:
            task = video_processing_queue.get()
            if task is None:
                break
            
            file_path, original_filename, category, doc_id = task
            process_video_to_transcript(file_path, original_filename, category, doc_id)
            
        except Exception as e:
            logger.error(f"Video processor error: {e}")
        finally:
            video_processing_queue.task_done()

# Start background worker
video_worker_thread = threading.Thread(target=video_processor_worker, daemon=True)
video_worker_thread.start()

# Update allowed_file function
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def is_video_file(filename):
    video_extensions = {'mp4', 'avi', 'mov', 'wmv', 'mkv'}
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in video_extensions
# Enhanced logging setup
def setup_logging():
    if not os.path.exists(LOGS_FOLDER):
        os.makedirs(LOGS_FOLDER)
    
    # Create formatters
    file_formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # File handler with rotation
    file_handler = RotatingFileHandler(
        os.path.join(LOGS_FOLDER, 'app.log'),
        maxBytes=10*1024*1024,  # 10MB
        backupCount=5
    )
    file_handler.setFormatter(file_formatter)
    file_handler.setLevel(logging.INFO)
    
    # Error file handler
    error_handler = RotatingFileHandler(
        os.path.join(LOGS_FOLDER, 'error.log'),
        maxBytes=10*1024*1024,
        backupCount=5
    )
    error_handler.setFormatter(file_formatter)
    error_handler.setLevel(logging.ERROR)
    
    # Configure root logger
    logging.basicConfig(
        level=logging.INFO,
        handlers=[file_handler, error_handler]
    )
    
    return logging.getLogger(__name__)

logger = setup_logging()

# Initialize RAG System with error handling and recovery
def initialize_rag_system():
    """Initialize RAG system with proper error handling and recovery."""
    try:
        logger.info("Initializing RAG System for Flask application...")
        
        # First, try to recover the system
        from rag_system import recover_rag_system
        rag = recover_rag_system()
        
        # Validate system
        status = rag.get_system_status()
        logger.info(f"RAG System initialized: {status.total_documents} documents, {len(status.categories)} categories")
        
        # If no documents but vector stores exist, try to rebuild
        if status.total_documents == 0 and len(status.vector_stores_loaded) > 0:
            logger.warning("No documents loaded but vector stores exist. Checking data consistency...")
            
        return rag
        
    except Exception as e:
        logger.error(f"Failed to initialize RAG system: {e}")
        # Create a basic RAG system instance
        return RAGSystem()

rag_system = initialize_rag_system()

# Session tracking
class SessionTracker:
    def __init__(self):
        self.sessions_file = os.path.join(SESSIONS_FOLDER, 'sessions.json')
        self.sessions = self.load_sessions()
    
    def load_sessions(self):
        if os.path.exists(self.sessions_file):
            try:
                with open(self.sessions_file, 'r') as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"Error loading sessions: {e}")
        return {}
    
    def save_sessions(self):
        try:
            with open(self.sessions_file, 'w') as f:
                json.dump(self.sessions, f, indent=2, default=str)
        except Exception as e:
            logger.error(f"Error saving sessions: {e}")
    
    def get_session_id(self):
        if 'session_id' not in session:
            session['session_id'] = str(uuid.uuid4())
            session['session_start'] = datetime.now().isoformat()
            self.sessions[session['session_id']] = {
                'session_id': session['session_id'],
                'start_time': session['session_start'],
                'messages': [],
                'category': None,
                'user_agent': request.headers.get('User-Agent', ''),
                'ip_address': request.remote_addr
            }
            self.save_sessions()
        return session['session_id']
    
    def add_message(self, session_id, role, content, category=None, sources=None, processing_time=None):
        if session_id in self.sessions:
            # Try to get processing_time from request if not provided, but handle context errors gracefully
            if processing_time is None:
                try:
                    processing_time = getattr(request, 'processing_time', 0)
                except RuntimeError:
                    # Working outside of request context
                    processing_time = 0
                    
            message = {
                'timestamp': datetime.now().isoformat(),
                'role': role,
                'content': content,
                'category': category,
                'sources': sources,
                'processing_time': processing_time
            }
            self.sessions[session_id]['messages'].append(message)
            if category:
                self.sessions[session_id]['category'] = category
            self.save_sessions()
    
    def get_session(self, session_id):
        return self.sessions.get(session_id)
    
    def get_all_sessions(self):
        # Return sessions sorted by start time (newest first)
        sessions_list = list(self.sessions.values())
        sessions_list.sort(key=lambda x: x['start_time'], reverse=True)
        for session_data in sessions_list:
            session_data['message_count'] = len(session_data['messages'])
        return sessions_list

session_tracker = SessionTracker()

# System metrics
class SystemMetrics:
    @staticmethod
    def get_performance_metrics():
        try:
            cpu_percent = psutil.cpu_percent(interval=1)
            memory = psutil.virtual_memory()
            disk = psutil.disk_usage('/')
            
            # Calculate uptime
            boot_time = psutil.boot_time()
            uptime_seconds = time.time() - boot_time
            uptime = str(timedelta(seconds=int(uptime_seconds)))
            
            return {
                'cpu_usage': round(cpu_percent, 1),
                'memory_usage': round(memory.percent, 1),
                'disk_usage': round(disk.percent, 1),
                'uptime': uptime,
                'total_memory': round(memory.total / (1024**3), 2),  # GB
                'available_memory': round(memory.available / (1024**3), 2),  # GB
            }
        except Exception as e:
            logger.error(f"Error getting performance metrics: {e}")
            return {
                'cpu_usage': 0,
                'memory_usage': 0,
                'disk_usage': 0,
                'uptime': 'Unknown'
            }
    
    @staticmethod
    def get_system_info():
        try:
            import platform
            return {
                'python_version': sys.version.split()[0],
                'platform': platform.platform(),
                'processor': platform.processor(),
                'flask_version': '2.3.3',  # Update as needed
                'system_start_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }
        except Exception as e:
            logger.error(f"Error getting system info: {e}")
            return {}

system_metrics = SystemMetrics()

# Log management
class LogManager:
    @staticmethod
    def get_logs(level=None, date_filter=None, limit=100):
        logs = []
        log_file = os.path.join(LOGS_FOLDER, 'app.log')
        
        try:
            if os.path.exists(log_file):
                with open(log_file, 'r') as f:
                    lines = f.readlines()
                    lines.reverse()  # Show newest first
                    
                    for line in lines[:limit]:
                        if line.strip():
                            parts = line.split(' - ')
                            if len(parts) >= 4:
                                timestamp = parts[0]
                                log_level = parts[2]
                                message = ' - '.join(parts[3:]).strip()
                                
                                # Apply filters
                                if level and log_level != level:
                                    continue
                                
                                logs.append({
                                    'timestamp': timestamp,
                                    'level': log_level,
                                    'message': message
                                })
        except Exception as e:
            logger.error(f"Error reading logs: {e}")
        
        return logs
    
    @staticmethod
    def clear_logs():
        try:
            log_files = [
                os.path.join(LOGS_FOLDER, 'app.log'),
                os.path.join(LOGS_FOLDER, 'error.log')
            ]
            for log_file in log_files:
                if os.path.exists(log_file):
                    open(log_file, 'w').close()
            return True
        except Exception as e:
            logger.error(f"Error clearing logs: {e}")
            return False

log_manager = LogManager()

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def login_required(f):
    def decorated_function(*args, **kwargs):
        if 'logged_in' not in session:
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    decorated_function.__name__ = f.__name__
    return decorated_function

def dev_login_required(f):
    def decorated_function(*args, **kwargs):
        if 'dev_logged_in' not in session:
            return redirect(url_for('devadmin_login'))
        return f(*args, **kwargs)
    decorated_function.__name__ = f.__name__
    return decorated_function

# Main routes
@app.route('/')
def index():
    return render_template(f'{UI_THEME}/index.html')

@app.route('/chat')
def chat_page():
    return render_template(f'{UI_THEME}/chat.html')

# Admin routes
@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        if username == ADMIN_USERNAME and check_password_hash(ADMIN_PASSWORD, password):
            session['logged_in'] = True
            logger.info(f"Admin login successful from {request.remote_addr}")
            return redirect(url_for('admin_dashboard'))
        else:
            logger.warning(f"Failed admin login attempt from {request.remote_addr}")
            return render_template(f'{UI_THEME}/admin.html', error='Invalid credentials')

    return render_template(f'{UI_THEME}/admin.html')

@app.route('/admin/logout')
def admin_logout():
    session.pop('logged_in', None)
    logger.info("Admin logout")
    return redirect(url_for('admin_login'))

@app.route('/admin')
@login_required
def admin_dashboard():
    categories = rag_system.get_categories()
    documents = rag_system.get_all_documents()
    return render_template(f'{UI_THEME}/admin.html', 
                         categories=categories, 
                         documents=documents,
                         logged_in=True)

# Developer Admin routes
@app.route('/devadmin/login', methods=['GET', 'POST'])
def devadmin_login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        if username == DEV_USERNAME and check_password_hash(DEV_PASSWORD, password):
            session['dev_logged_in'] = True
            logger.info(f"Developer admin login successful from {request.remote_addr}")
            return redirect(url_for('devadmin_dashboard'))
        else:
            logger.warning(f"Failed developer admin login attempt from {request.remote_addr}")
            return render_template(f'{UI_THEME}/devadmin.html', error='Invalid credentials')

    return render_template(f'{UI_THEME}/devadmin.html')


@app.route('/devadmin/logout')
def devadmin_logout():
    session.pop('dev_logged_in', None)
    logger.info("Developer admin logout")
    return redirect(url_for('devadmin_login'))

@app.route('/devadmin')
@dev_login_required
def devadmin_dashboard():
    # Get system statistics
    sessions = session_tracker.get_all_sessions()
    performance = system_metrics.get_performance_metrics()
    system_info = system_metrics.get_system_info()
    logs = log_manager.get_logs(limit=50)
    
    # Calculate statistics
    total_sessions = len(sessions)
    total_messages = sum(len(s.get('messages', [])) for s in sessions)
    error_count = len([log for log in logs if log.get('level') == 'ERROR'])
    
    # Calculate average response time
    all_messages = []
    for s in sessions:
        all_messages.extend(s.get('messages', []))
    response_times = [m.get('processing_time', 0) for m in all_messages if m.get('processing_time')]
    avg_response_time = round(sum(response_times) / len(response_times)) if response_times else 0
    
    categories = rag_system.get_categories()
    documents = rag_system.get_all_documents()
    
    # Calculate vector count
    vector_count = 0
    for cat in categories:
        if cat in rag_system.vector_stores:
            vs = rag_system.vector_stores[cat]
            if hasattr(vs, 'index') and hasattr(vs.index, 'ntotal'):
                vector_count += vs.index.ntotal

    return render_template(f'{UI_THEME}/devadmin.html',
                         dev_logged_in=True,
                         sessions=sessions,
                         total_sessions=total_sessions,
                         total_messages=total_messages,
                         error_count=error_count,
                         avg_response_time=avg_response_time,
                         logs=logs,
                         categories=categories,
                         documents=documents,
                         total_documents=len(documents),
                         cpu_usage=performance.get('cpu_usage', 0),
                         memory_usage=performance.get('memory_usage', 0),
                         disk_usage=performance.get('disk_usage', 0),
                         vector_count=vector_count,
                         avg_query_time=avg_response_time,
                         uptime=performance.get('uptime', 'Unknown'),
                         python_version=system_info.get('python_version', 'Unknown'),
                         flask_version='2.3.3',
                         openai_status='Connected' if rag_system.api_key else 'Not Connected',
                         faiss_version='1.7.4',
                         system_start_time=system_info.get('system_start_time', 'Unknown'))

@app.route('/devadmin/session/<session_id>')
@dev_login_required
def devadmin_session_detail(session_id):
    session_detail = session_tracker.get_session(session_id)
    if not session_detail:
        return redirect(url_for('devadmin_dashboard'))
    
    categories = rag_system.get_categories()
    documents = rag_system.get_all_documents()

    return render_template(f'{UI_THEME}/devadmin.html',
                         dev_logged_in=True,
                         session_detail=session_detail,
                         categories=categories,
                         documents=documents)

# Developer Admin API routes
@app.route('/devadmin/api/logs')
@dev_login_required
def devadmin_api_logs():
    level = request.args.get('level')
    date_filter = request.args.get('date')
    logs = log_manager.get_logs(level=level, date_filter=date_filter)
    return jsonify({'logs': logs})

@app.route('/devadmin/api/clear-logs', methods=['POST'])
@dev_login_required
def devadmin_api_clear_logs():
    success = log_manager.clear_logs()
    return jsonify({'success': success, 'message': 'Logs cleared successfully' if success else 'Failed to clear logs'})

@app.route('/devadmin/api/test-query', methods=['POST'])
@dev_login_required
def devadmin_api_test_query():
    try:
        data = request.get_json()
        category = data.get('category')
        query = data.get('query')
        
        start_time = time.time()
        response = rag_system.query(query, category)
        processing_time = round((time.time() - start_time) * 1000)
        
        return jsonify({
            'success': True,
            'response': response.answer,
            'sources': response.sources,
            'processing_time': processing_time
        })
    except Exception as e:
        logger.error(f"Error in test query: {e}")
        return jsonify({'success': False, 'error': str(e)})

@app.route('/devadmin/api/reload-vectors', methods=['POST'])
@dev_login_required
def devadmin_api_reload_vectors():
    try:
        rag_system._load_existing_indexes()
        logger.info("Vector stores reloaded successfully")
        return jsonify({'success': True, 'message': 'Vector stores reloaded successfully'})
    except Exception as e:
        logger.error(f"Error reloading vectors: {e}")
        return jsonify({'success': False, 'message': f'Error reloading vectors: {str(e)}'})

@app.route('/devadmin/api/clear-cache', methods=['POST'])
@dev_login_required
def devadmin_api_clear_cache():
    try:
        # Clear any application cache here
        logger.info("Cache cleared successfully")
        return jsonify({'success': True, 'message': 'Cache cleared successfully'})
    except Exception as e:
        logger.error(f"Error clearing cache: {e}")
        return jsonify({'success': False, 'message': f'Error clearing cache: {str(e)}'})

@app.route('/devadmin/api/export-logs')
@dev_login_required
def devadmin_api_export_logs():
    try:
        log_file = os.path.join(LOGS_FOLDER, 'app.log')
        if os.path.exists(log_file):
            return send_file(log_file, as_attachment=True, download_name=f'system_logs_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log')
        else:
            return jsonify({'error': 'Log file not found'}), 404
    except Exception as e:
        logger.error(f"Error exporting logs: {e}")
        return jsonify({'error': str(e)}), 500

@app.route('/devadmin/api/reset-system', methods=['POST'])
@dev_login_required
def devadmin_api_reset_system():
    try:
        # Reset sessions
        session_tracker.sessions = {}
        session_tracker.save_sessions()
        
        # Clear logs
        log_manager.clear_logs()
        
        logger.info("System reset completed")
        return jsonify({'success': True, 'message': 'System reset completed'})
    except Exception as e:
        logger.error(f"Error resetting system: {e}")
        return jsonify({'success': False, 'message': f'Error resetting system: {str(e)}'})

@app.route('/devadmin/api/performance')
@dev_login_required
def devadmin_api_performance():
    performance = system_metrics.get_performance_metrics()
    return jsonify(performance)

# API routes
@app.route('/api/system/status')
def get_system_status():
    """Get RAG system status for debugging"""
    try:
        status = rag_system.get_system_status()
        
        # Get additional debugging info
        debug_info = {
            'total_documents': status.total_documents,
            'categories': status.categories,
            'vector_stores_loaded': status.vector_stores_loaded,
            'documents_by_category': {}
        }
        
        # Get document counts per category
        for category in status.categories:
            docs = rag_system.document_manager.get_documents_by_category(category)
            debug_info['documents_by_category'][category] = len(docs)
        
        return jsonify({
            'success': True,
            'status': debug_info
        })
        
    except Exception as e:
        logger.error(f"Error getting system status: {str(e)}")
        return jsonify({
            'success': False, 
            'message': f'Error getting system status: {str(e)}'
        })

@app.route('/api/categories')
def get_categories():
    categories = rag_system.get_categories()
    return jsonify(categories)

@app.route('/api/categories/detailed')
def get_categories_detailed():
    """Get categories with full details including UUIDs and metadata"""
    try:
        categories = rag_system.get_categories_with_details()
        return jsonify({'success': True, 'categories': categories})
    except Exception as e:
        logger.error(f"Error getting detailed categories: {str(e)}")
        return jsonify({'success': False, 'message': 'Failed to get categories'})

@app.route('/api/create_category', methods=['POST'])
@login_required
def create_category():
    try:
        data = request.get_json()
        category_name = data.get('name', '').strip()
        description = data.get('description', '').strip()
        
        if not category_name:
            return jsonify({'success': False, 'message': 'Category name is required'})
        
        result = rag_system.create_category(category_name, description)
        
        if result['success']:
            logger.info(f"Category created: {category_name}")
        
        return jsonify(result)
    
    except Exception as e:
        logger.error(f"Error creating category: {str(e)}")
        return jsonify({'success': False, 'message': 'Failed to create category'})

@app.route('/api/upload', methods=['POST'])
@login_required
def upload_file():
    try:
        if 'file' not in request.files:
            return jsonify({'success': False, 'message': 'No file selected'})
        
        file = request.files['file']
        category = request.form.get('category', '').strip()
        
        if file.filename == '':
            return jsonify({'success': False, 'message': 'No file selected'})
        
        if not category:
            return jsonify({'success': False, 'message': 'Category is required'})
        
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            unique_filename = f"{uuid.uuid4()}_{filename}"
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
            file.save(filepath)
            
            # Check if it's a video file
            if is_video_file(filename):
                doc_id = str(uuid.uuid4())
                
                # Add to processing queue
                video_processing_queue.put((filepath, filename, category, doc_id))
                
                # Set initial processing status
                processing_status[doc_id] = {
                    'status': 'queued',
                    'message': 'Video queued for processing...',
                    'progress': 0,
                    'filename': filename,
                    'category': category
                }
                
                logger.info(f"Video {filename} queued for processing with ID {doc_id}")
                return jsonify({
                    'success': True,
                    'message': f'Video {filename} is being processed in background',
                    'doc_id': doc_id,
                    'is_video': True
                })
            else:
                # Process non-video files normally
                success = rag_system.process_document(filepath, filename, category)
                
                if success:
                    logger.info(f"File uploaded and processed: {filename} in category {category}")
                    return jsonify({
                        'success': True,
                        'message': f'File {filename} uploaded and processed successfully',
                        'is_video': False
                    })
                else:
                    if os.path.exists(filepath):
                        os.remove(filepath)
                    return jsonify({'success': False, 'message': 'Failed to process document'})
        
        else:
            return jsonify({'success': False, 'message': 'Invalid file type'})
    
    except Exception as e:
        logger.error(f"Error uploading file: {str(e)}")
        return jsonify({'success': False, 'message': 'Upload failed'})
@app.route('/api/processing_status/<doc_id>')
@login_required
def get_processing_status(doc_id):
    """Get processing status for a specific document"""
    status = processing_status.get(doc_id, {
        'status': 'not_found',
        'message': 'Processing status not found',
        'progress': 0
    })
    return jsonify(status)

@app.route('/api/all_processing_status')
@login_required
def get_all_processing_status():
    """Get all current processing statuses"""
    return jsonify(processing_status)

@app.route('/api/upload_multiple', methods=['POST'])
@login_required
def upload_multiple_files():
    """Handle multiple file uploads"""
    try:
        files = request.files.getlist('files')
        category = request.form.get('category', '').strip()
        
        if not files or len(files) == 0:
            return jsonify({'success': False, 'message': 'No files selected'})
        
        if not category:
            return jsonify({'success': False, 'message': 'Category is required'})
        
        results = []
        
        for file in files:
            if file.filename == '':
                continue
                
            if file and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                unique_filename = f"{uuid.uuid4()}_{filename}"
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
                file.save(filepath)
                
                if is_video_file(filename):
                    doc_id = str(uuid.uuid4())
                    video_processing_queue.put((filepath, filename, category, doc_id))
                    
                    processing_status[doc_id] = {
                        'status': 'queued',
                        'message': 'Video queued for processing...',
                        'progress': 0,
                        'filename': filename,
                        'category': category
                    }
                    
                    results.append({
                        'filename': filename,
                        'success': True,
                        'message': 'Queued for processing',
                        'doc_id': doc_id,
                        'is_video': True
                    })
                else:
                    success = rag_system.process_document(filepath, filename, category)
                    results.append({
                        'filename': filename,
                        'success': success,
                        'message': 'Processed successfully' if success else 'Processing failed',
                        'is_video': False
                    })
            else:
                results.append({
                    'filename': file.filename,
                    'success': False,
                    'message': 'Invalid file type',
                    'is_video': False
                })
        
        return jsonify({
            'success': True,
            'message': f'Processed {len(results)} files',
            'results': results
        })
        
    except Exception as e:
        logger.error(f"Error uploading multiple files: {str(e)}")
        return jsonify({'success': False, 'message': 'Multiple upload failed'})
    

@app.route('/api/delete_document', methods=['POST'])
@login_required
def delete_document():
    try:
        data = request.get_json()
        doc_id = data.get('doc_id')
        
        if not doc_id:
            return jsonify({'success': False, 'message': 'Document ID is required'})
        
        success = rag_system.delete_document(doc_id)
        
        if success:
            logger.info(f"Document deleted: {doc_id}")
            return jsonify({'success': True, 'message': 'Document deleted successfully'})
        else:
            return jsonify({'success': False, 'message': 'Failed to delete document'})
    
    except Exception as e:
        logger.error(f"Error deleting document: {str(e)}")
        return jsonify({'success': False, 'message': 'Failed to delete document'})

@app.route('/api/delete_category', methods=['POST'])
@login_required
def delete_category():
    try:
        data = request.get_json()
        category_name = data.get('category')
        
        if not category_name:
            return jsonify({'success': False, 'message': 'Category name is required'})
        
        result = rag_system.delete_category(category_name)
        
        if result['success']:
            logger.info(f"Category deleted: {category_name}")
        
        return jsonify(result)
    
    except Exception as e:
        logger.error(f"Error deleting category: {str(e)}")
        return jsonify({'success': False, 'message': 'Failed to delete category'})

@app.route('/api/rename_category', methods=['POST'])
@login_required
def rename_category():
    try:
        data = request.get_json()
        old_name = data.get('old_name')
        new_name = data.get('new_name')
        
        if not old_name or not new_name:
            return jsonify({'success': False, 'message': 'Both old name and new name are required'})
        
        if old_name.strip() == new_name.strip():
            return jsonify({'success': False, 'message': 'New name must be different from old name'})
        
        result = rag_system.rename_category(old_name.strip(), new_name.strip())
        
        if result['success']:
            logger.info(f"Category renamed from '{old_name}' to '{new_name}'")
        
        return jsonify(result)
    
    except Exception as e:
        logger.error(f"Error renaming category: {str(e)}")
        return jsonify({'success': False, 'message': 'Failed to rename category'})

@app.route('/api/rebuild_vectors', methods=['POST'])
@login_required
def rebuild_vectors():
    try:
        data = request.get_json()
        category = data.get('category')
        
        if category:
            success = rag_system.rebuild_vector_store(category)
            message = f"Vector store rebuilt for {category}" if success else f"Failed to rebuild {category}"
        else:
            # Rebuild all categories
            rebuilt = []
            for cat in rag_system.categories:
                if rag_system.rebuild_vector_store(cat):
                    rebuilt.append(cat)
            
            success = len(rebuilt) > 0
            message = f"Rebuilt vector stores for: {', '.join(rebuilt)}" if success else "Failed to rebuild any vector stores"
        
        return jsonify({'success': success, 'message': message})
        
    except Exception as e:
        logger.error(f"Error rebuilding vectors: {e}")
        return jsonify({'success': False, 'message': str(e)})
# Error handlers
@app.errorhandler(404)
def not_found_error(error):
    logger.warning(f"404 error: {request.url}")
    return jsonify({'error': 'Not found'}), 404

@app.errorhandler(500)
def internal_error(error):
    logger.error(f"500 error: {error}")
    return jsonify({'error': 'Internal server error'}), 500

if __name__ == '__main__':
    logger.info("Starting RAG System with Developer Admin Panel")
    app.run(debug=True, host='0.0.0.0', port=5000)